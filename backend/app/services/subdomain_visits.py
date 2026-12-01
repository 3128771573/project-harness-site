"""Private CLI ingestion and superadmin queries for allowlisted edge HTTP logs."""
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from sqlalchemy import func, or_, select
from ..models import AppSetting
from ..subdomain_models import SubdomainVisit
from ..config import settings
from .client import parse_device

HOSTS = ('test.platformharness.ltd', 's.platformharness.ltd', 'status.platformharness.ltd')
STATUS_KEY = 'subdomain.logs.collector'


def normalize(event, at=None):
    at = at or datetime.now(timezone.utc)
    if not isinstance(event, dict) or event.get('v') != 1 or event.get('host') not in HOSTS:
        raise ValueError('invalid source')
    if not re.fullmatch('[a-fA-F0-9]{32}', str(event.get('id', ''))):
        raise ValueError('invalid request ID')
    timestamp = datetime.fromisoformat(event['time'].replace('Z', '+00:00'))
    if timestamp.tzinfo is None or timestamp > at + timedelta(minutes=5):
        raise ValueError('invalid timestamp')
    days = settings.log_retention['security_days']
    if days > 0 and timestamp < at - timedelta(days=days):
        raise ValueError('outside retention')
    value = None
    for candidate in (event.get('ip'), event.get('peer')):
        try:
            value = str(ip_address(candidate));break
        except (ValueError, TypeError):pass
    method = str(event.get('method', '')).upper()
    if not re.fullmatch('[A-Z]{1,10}', method):raise ValueError('invalid method')
    status = event.get('status')
    if type(status) is not int or not 100 <= status <= 599:raise ValueError('invalid status')
    path = re.sub(r'[\x00-\x1f\x7f]', '', str(event.get('path', ''))).split('?', 1)[0].split('#', 1)[0]
    if not path.startswith('/') or path.startswith('//'):raise ValueError('invalid path')
    content = str(event.get('content_type', '')).lower()
    kind = 'api' if path == '/api' or path.startswith('/api/') else 'redirect' if 300 <= status < 400 else 'page' if content.startswith('text/html') else 'resource' if re.search(r'\.(?:js|css|png|jpe?g|svg|ico|woff2?|webp|gif|map)$', path, re.I) else 'other'
    ua = re.sub(r'[\x00-\x1f\x7f]', '', str(event.get('ua', '')))[:512]
    return dict(id=str(uuid.UUID(hex=event['id'])), host=event['host'], ip=value,
        user_agent=ua, device=parse_device(ua), path=path[:255], method=method, kind=kind,
        status_code=status, created_time=timestamp.astimezone(timezone.utc))


async def ingest(db, events, *, backlog=0):
    if not isinstance(events, list) or len(events) > 500:raise ValueError('invalid batch')
    values=[];ignored=0;at=datetime.now(timezone.utc)
    for item in events:
        try:values.append(normalize(item, at))
        except (ValueError, TypeError, KeyError, AttributeError):ignored+=1
    inserted=0
    if values:
        if db.bind.dialect.name == 'postgresql':
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        result = await db.execute(insert(SubdomainVisit).values(values).on_conflict_do_nothing(index_elements=['id']).returning(SubdomainVisit.id))
        inserted=len(result.scalars().all())
    record=await db.get(AppSetting, STATUS_KEY)
    previous=json.loads(record.value) if record and record.value else {}
    health={'started_at':previous.get('started_at') or at.isoformat(), 'last_ingested_at':at.isoformat(),
            'backlog_bytes':max(0,int(backlog)), 'last_inserted':inserted, 'last_ignored':ignored}
    if record:record.value=json.dumps(health)
    else:db.add(AppSetting(key=STATUS_KEY,value=json.dumps(health)))
    await db.commit()
    return {'processed':len(events),'inserted':inserted,'ignored':ignored}


async def list_visits(db, *, page, page_size, host=None, keyword=None):
    filters=[]
    if host:filters.append(SubdomainVisit.host == host)
    if keyword:
        pattern='%'+keyword.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        filters.append(or_(*(column.ilike(pattern,escape='\\') for column in (SubdomainVisit.host,SubdomainVisit.path,SubdomainVisit.ip))))
    total=(await db.execute(select(func.count()).select_from(SubdomainVisit).where(*filters))).scalar_one()
    rows=(await db.execute(select(SubdomainVisit).where(*filters).order_by(SubdomainVisit.created_time.desc(),SubdomainVisit.id.desc()).limit(page_size).offset((page-1)*page_size))).scalars().all()
    status=await db.get(AppSetting, STATUS_KEY)
    return {'total':total,'items':[{key:getattr(row,key) for key in ('id','host','ip','device','user_agent','path','method','kind','status_code','created_time')} for row in rows],
            'collection':json.loads(status.value) if status and status.value else None}
