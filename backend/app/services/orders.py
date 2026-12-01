import hashlib
import io
import json
import secrets
import re
from datetime import datetime, timedelta
from urllib.parse import urlencode
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select, update
from ..order_models import OrderRecord, OrderEvent, OrderPayment, OrderAttachment, OrderArchive, ident
from .audit import record_audit
from .client import client_ip
from .order_security import digest, fingerprint, now, seal, unseal, utc

STAGES={'confirmed':'已确认','in_progress':'进行中','ready':'待交付','shipped':'已发货','received':'已收货','delivered':'已交付','completed':'已完成','on_hold':'暂缓','cancelled':'已取消'}
CARRIERS={'sf':'顺丰','ems':'邮政 / EMS','yto':'圆通','zto':'中通','sto':'申通','yunda':'韵达','jd':'京东','other':'其他承运方'}

def new_number():
    # Ten numeric digits; this identifier is not an authentication credential.
    return str(1_000_000_000+secrets.randbelow(9_000_000_000))

def normalize_number(value):
    compact=re.sub(r'[\s\-–—－]+','',value).upper()
    if len(compact)==10:
        return compact if compact.isascii() and compact.isdigit() else compact[:5]+'-'+compact[5:]
    # Previously issued numbers keep their stored format and remain valid.
    return re.sub(r'\s+','',value).upper()

async def get_order(db, order_id, version=None):
    row=(await db.execute(select(OrderRecord).where(OrderRecord.id==order_id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if not row:raise HTTPException(404,'订单不存在')
    if version is not None and row.version!=version:raise HTTPException(409,'订单已被其他窗口更新，请刷新后重试；当前输入保留')
    return row

async def repeated(db, order_id, request_key, body):
    event=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==order_id,OrderEvent.request_key==str(request_key)))).scalar_one_or_none()
    if event and event.request_fingerprint!=fingerprint(body):raise HTTPException(409,'重复请求标识对应的内容不同，请重新提交')
    return event

async def require_writable(db,row):
    archived=await db.get(OrderArchive,row.id)
    if archived and archived.archived:raise HTTPException(409,'订单已归档，请恢复后再修改业务记录')

def delivery_mode(row):
    value=unseal(row.private_cipher,'order:'+row.id).get('delivery_mode','auto')
    return ('service' if row.kind=='service' else 'shipping') if value=='auto' else value

def chain_digest(event):
    fields={k:getattr(event,k) for k in ['id','order_id','seq','request_key','request_fingerprint','kind','customer_visible','actor_uid','actor_name','actor_ip','previous_hash','state_hash']}
    fields.update(occurred_at=utc(event.occurred_at).isoformat(),recorded_at=utc(event.recorded_at).isoformat(),payload_hash=hashlib.sha256(event.payload_cipher).hexdigest())
    return digest('order-audit-chain',json.dumps(fields,sort_keys=True,separators=(',',':')))

def projection_hash(order, changes=None):
    changes=changes or {}
    value={k:changes.get(k,getattr(order,k)) for k in ('id','number','title','kind','stage','total_cents','suffix_hash','query_enabled','access_version','link_enabled','link_grace_hours','link_version')}
    closed=changes.get('closed_at',order.closed_at)
    value['closed_at']=utc(closed).isoformat() if closed else None
    value['private_hash']=hashlib.sha256(changes.get('private_cipher',order.private_cipher)).hexdigest()
    return fingerprint(value)

def link_cutoff(row):
    return utc(row.closed_at)+timedelta(hours=row.link_grace_hours) if row.closed_at else None

def link_open(row):
    cutoff=link_cutoff(row)
    return row.link_enabled and (cutoff is None or cutoff>now())

async def append_event(db, order, actor, request, key, body, kind, payload, visible=False, occurred_at=None, changes=None):
    event=OrderEvent(id=ident(),order_id=order.id,seq=order.version+1,request_key=str(key),request_fingerprint=fingerprint(body),kind=kind,
        customer_visible=visible,actor_uid=actor.uid,actor_name=actor.username,actor_ip=client_ip(request),
        occurred_at=occurred_at or now(),recorded_at=now(),previous_hash=order.head_hash,payload_cipher=b'',state_hash=projection_hash(order,changes))
    event.payload_cipher=seal(payload,'event:'+event.id)
    event.digest=chain_digest(event)
    values={**(changes or {}),'version':event.seq,'head_hash':event.digest,'updated_at':event.recorded_at}
    result=await db.execute(update(OrderRecord).where(OrderRecord.id==order.id,OrderRecord.version==order.version).values(**values))
    if result.rowcount!=1:
        await db.rollback();raise HTTPException(409,'订单同时被更新，请刷新后重试')
    db.add(event);await db.flush()
    await record_audit(db,actor=actor,action='order.'+kind,resource='orders/'+order.id,
        detail=f'订单修订 {event.seq}; 事件 {event.id}; 链 {event.digest}',ip=client_ip(request))
    await db.refresh(order)
    return event

async def payment_totals(db, order_id):
    rows=(await db.execute(select(OrderPayment.direction,func.sum(OrderPayment.amount_cents)).where(OrderPayment.order_id==order_id,OrderPayment.voided_at.is_(None)).group_by(OrderPayment.direction))).all()
    sums=dict(rows);received=sums.get('received',0);refunded=sums.get('refund',0)
    return {'received_cents':received,'refunded_cents':refunded,'net_cents':received-refunded}

async def valid_attachments(db, order_id, ids, purpose=None):
    strings=[str(x) for x in ids]
    if not strings:return []
    if len(set(strings))!=len(strings):raise HTTPException(422,'图片不能重复引用')
    rows=(await db.execute(select(OrderAttachment).where(OrderAttachment.order_id==order_id,OrderAttachment.id.in_(strings)))).scalars().all()
    if len(rows)!=len(strings) or (purpose and any(r.purpose!=purpose for r in rows)):
        raise HTTPException(422,'图片不属于该订单或用途不匹配')
    return rows

def attachment_out(row):
    return {'id':row.id,'label':row.label,'purpose':row.purpose,'original_sha256':row.original_sha256,'original_bytes':row.original_bytes,'created_at':utc(row.created_at)}

def event_out(row, customer=False):
    payload=unseal(row.payload_cipher,'event:'+row.id)
    result={'id':row.id,'seq':row.seq,'kind':row.kind,'customer_visible':row.customer_visible,
            'occurred_at':utc(row.occurred_at),'recorded_at':utc(row.recorded_at),'payload':payload}
    if not customer:result.update(actor_name=row.actor_name,actor_uid=row.actor_uid,actor_ip=row.actor_ip,previous_hash=row.previous_hash,digest=row.digest,state_hash=row.state_hash)
    return result

async def public_order(db, row):
    totals=await payment_totals(db,row.id)
    events=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==row.id,OrderEvent.customer_visible.is_(True)).order_by(OrderEvent.seq.desc()))).scalars().all()
    payments=(await db.execute(select(OrderPayment).where(OrderPayment.order_id==row.id,OrderPayment.voided_at.is_(None)).order_by(OrderPayment.occurred_at.desc()))).scalars().all()
    mode=delivery_mode(row)
    stage_label=({'pickup':'已自提','service':'服务已履行'}.get(mode,'已交付') if row.stage=='delivered' else ('待发货' if row.stage=='ready' and mode=='shipping' else STAGES[row.stage]))
    return {'number':row.number,'title':row.title,'kind':row.kind,'delivery_mode':mode,'stage':row.stage,'stage_label':stage_label,
        'total_cents':row.total_cents,**totals,'version':row.version,'created_at':utc(row.created_at),'updated_at':utc(row.updated_at),
        'events':[event_out(e,True) for e in events],
        'payments':[{'direction':p.direction,'amount_cents':p.amount_cents,'occurred_at':utc(p.occurred_at)} for p in payments],
        'payment_notice':'金额由管理人员手工登记，单位为人民币，不代表本站已核验实际到账；请通过原沟通渠道核对。'}

async def admin_order(db, row):
    result=await public_order(db,row)
    archive=await db.get(OrderArchive,row.id)
    result.update(archived=bool(archive and archive.archived),archived_at=utc(archive.archived_at) if archive and archive.archived_at else None,archive_reason=archive.reason if archive else '')
    events=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==row.id).order_by(OrderEvent.seq.desc()))).scalars().all()
    payments=(await db.execute(select(OrderPayment).where(OrderPayment.order_id==row.id).order_by(OrderPayment.occurred_at.desc()))).scalars().all()
    files=(await db.execute(select(OrderAttachment).where(OrderAttachment.order_id==row.id).order_by(OrderAttachment.created_at.desc()))).scalars().all()
    result.update(id=row.id,query_enabled=row.query_enabled,access_version=row.access_version,link_enabled=row.link_enabled,link_grace_hours=row.link_grace_hours,
                  link_version=row.link_version,closed_at=utc(row.closed_at) if row.closed_at else None,link_cutoff=link_cutoff(row),link_open=link_open(row),
                  private=unseal(row.private_cipher,'order:'+row.id),head_hash=row.head_hash,
                  events=[event_out(e) for e in events],attachments=[attachment_out(f) for f in files],
                  payments=[{'id':p.id,'event_id':p.event_id,'direction':p.direction,'amount_cents':p.amount_cents,'occurred_at':utc(p.occurred_at),'voided_at':utc(p.voided_at) if p.voided_at else None,
                    **unseal(p.details_cipher,'payment:'+p.id)} for p in payments])
    return result

async def integrity(db,row):
    events=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==row.id).order_by(OrderEvent.seq))).scalars().all()
    previous='0'*64
    for index,event in enumerate(events,1):
        if event.seq!=index or event.previous_hash!=previous or event.digest!=chain_digest(event):return False
        previous=event.digest
    if not (events and len(events)==row.version and previous==row.head_hash and events[-1].state_hash==projection_hash(row)):return False
    archive=await db.get(OrderArchive,row.id)
    archive_events=[event for event in events if event.kind in ('archive','restore')]
    if archive_events:
        last=archive_events[-1]
        if not archive or archive.archived!=(last.kind=='archive'):return False
        if archive.archived and (not archive.archived_at or utc(archive.archived_at)!=utc(last.recorded_at)):return False
        if archive.reason and unseal(last.payload_cipher,'event:'+last.id).get('text')!=archive.reason:return False
    elif archive and archive.archived:return False
    payments=(await db.execute(select(OrderPayment).where(OrderPayment.order_id==row.id))).scalars().all()
    payloads={e.id:unseal(e.payload_cipher,'event:'+e.id) for e in events}
    expected_payments={p['payment_id'] for p in payloads.values() if 'payment_id' in p and 'direction' in p and 'amount_cents' in p}
    if {p.id for p in payments}!=expected_payments:return False
    for payment in payments:
        event=next((e for e in events if e.id==payment.event_id and e.kind=='payment'),None)
        if not event:return False
        item=payloads[event.id]
        if item['payment_id']!=payment.id or item['amount_cents']!=payment.amount_cents or item['direction']!=payment.direction or utc(payment.occurred_at)!=utc(event.occurred_at):return False
        voids=[e for e in events if e.kind=='payment_void' and payloads[e.id].get('payment_id')==payment.id]
        if bool(voids)!=bool(payment.voided_at) or len(voids)>1:return False
        if voids and utc(payment.voided_at)!=utc(voids[0].recorded_at):return False
    return True

def normalized_image(raw):
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if src.format not in ('PNG','JPEG','WEBP') or src.width*src.height>12_000_000 or getattr(src,'n_frames',1)!=1:
                raise ValueError()
            mime=Image.MIME[src.format];src.load();image=ImageOps.exif_transpose(src).convert('RGBA');image.thumbnail((1600,1600))
            background=Image.new('RGB',image.size,'white');background.paste(image,mask=image.getchannel('A'))
            output=io.BytesIO();background.save(output,format='WEBP',quality=85,method=4)
        if output.tell()>1024*1024:raise ValueError()
        return output.getvalue(),mime
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'请上传单张 JPG、PNG 或 WebP 图片；最多 1200 万像素，预览需小于 1 MB')

def tracking_url(number):
    # No third-party request occurs until the customer explicitly follows this link.
    return 'https://www.kuaidi100.com/?'+urlencode({'nu':number})
