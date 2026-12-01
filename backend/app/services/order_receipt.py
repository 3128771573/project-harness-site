"""Receipt QR state and retained visit history; never grants order access."""
import hmac
import re
from ipaddress import ip_address
from sqlalchemy import func, select
from fastapi import HTTPException
from ..order_models import OrderArchive, OrderEvent, OrderQueryLog, OrderRecord
from .client import client_ip
from .geolocation import lookup
from .order_security import digest, utc
from .orders import delivery_mode

TOKEN = re.compile(r'^rc_([a-f0-9]{32})_([1-9][0-9]{0,9})_([a-f0-9]{64})$')


def qr_token(row):
    compact = row.id.replace('-', '')
    version = str(row.access_version)
    return f'rc_{compact}_{version}_{digest("receipt-qr", compact+":"+version)}'


def token_order(token):
    match = TOKEN.fullmatch(token)
    if not match:
        raise HTTPException(410, '此收货二维码已失效，请联系管理人员')
    compact, version, signature = match.groups()
    if not hmac.compare_digest(signature, digest('receipt-qr', compact+':'+version)):
        raise HTTPException(410, '此收货二维码已失效，请联系管理人员')
    import uuid
    return str(uuid.UUID(hex=compact)), int(version)


def masked_ip(value):
    try:
        address = ip_address(value or '')
        if address.version == 4:
            return '.'.join(str(address).split('.')[:2]) + '.*.*'
        return ':'.join(address.exploded.split(':')[:3]) + ':…'
    except ValueError:
        return 'IP 未知'


async def state(db, row):
    receipt = (await db.execute(select(OrderEvent).where(OrderEvent.order_id == row.id,
        OrderEvent.kind == 'receipt').order_by(OrderEvent.seq.desc()).limit(1))).scalar_one_or_none()
    if row.stage == 'cancelled':
        value = 'cancelled'
    elif row.stage == 'completed':
        value = 'completed'
    elif row.stage == 'received' or receipt:
        value = 'received'
    else:
        archive = await db.get(OrderArchive, row.id)
        value = 'pending' if row.query_enabled and delivery_mode(row) == 'shipping' and row.stage == 'shipped' and not (archive and archive.archived) else 'unavailable'
    return {'state': value, 'confirmed_at': utc(receipt.recorded_at) if receipt else None}


async def visit(db, row, request, visit_id):
    """Caller holds the order row lock; one page nonce is idempotent across retries."""
    key = digest('receipt-visit', row.id + ':' + str(visit_id))
    exists = (await db.execute(select(OrderQueryLog.id).where(OrderQueryLog.order_id == row.id,
        OrderQueryLog.result == 'receipt_scan', OrderQueryLog.subject_hash == key).limit(1))).scalar_one_or_none()
    if not exists:
        db.add(OrderQueryLog(order_id=row.id, subject_hash=key, result='receipt_scan',
            ip=client_ip(request), device=request.headers.get('user-agent', '')[:200]))
        await db.flush()
    return await history(db, row, key)


async def history(db, row, current_key=None):
    condition = (OrderQueryLog.order_id == row.id, OrderQueryLog.result == 'receipt_scan')
    count = (await db.execute(select(func.count()).select_from(OrderQueryLog).where(*condition))).scalar_one()
    previous = (await db.execute(select(OrderQueryLog).where(*condition,
        OrderQueryLog.subject_hash != current_key if current_key else True)
        .order_by(OrderQueryLog.created_at.desc(), OrderQueryLog.id.desc()).limit(3))).scalars().all()
    recent = []
    for item in previous:
        region = lookup(item.ip)
        recent.append({'at': utc(item.created_at), 'ip': masked_ip(item.ip),
            'region': region['label'] if region['source'] == 'ip2region' else '地区无法确定'})
    return {'recorded_visits': count, 'previous_visits': max(0, count - (1 if current_key else 0)), 'recent': recent}


async def scan(db, token, request, visit_id):
    order_id, version = token_order(token)
    row = (await db.execute(select(OrderRecord).where(OrderRecord.id == order_id)
        .with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if not row or row.access_version != version or not row.query_enabled:
        raise HTTPException(410, '此收货二维码已失效，请联系管理人员')
    result = {'order_number': row.number, **await state(db, row), **await visit(db, row, request, visit_id)}
    await db.commit()
    return result
