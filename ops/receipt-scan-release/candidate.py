"""Synthetic PostgreSQL candidate only; no production test hook or credentials."""
import asyncio, concurrent.futures, hashlib, importlib.util, json, os, urllib.request, urllib.error, uuid
from datetime import timedelta
from urllib.parse import urlsplit, parse_qs
assert os.environ.get('SUPERADMIN_USERNAME')=='feature_qa_owner'
assert '@pg:5432/feature_qa' in os.environ['DATABASE_URL']
BASE='http://127.0.0.1:8000/api/v1'
UA='receipt-scan-isolated-candidate'

def request(path,body=None,token=None,expected=200,method=None,grant=None,raw=False):
    headers={'Content-Type':'application/json','User-Agent':UA}
    if token:headers['Authorization']='Bearer '+token
    if grant:headers['X-Query-Token']=grant
    req=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method or ('POST' if body is not None else 'GET'))
    try:
        with urllib.request.urlopen(req,timeout=20) as response:code=response.status;data=response.read();response_headers=dict(response.headers)
    except urllib.error.HTTPError as e:code=e.code;data=e.read();response_headers=dict(e.headers)
    assert code==expected,(path,code,expected)
    return (data,response_headers) if raw else json.loads(data) if data else None

async def main():
    from sqlalchemy import select,func
    from app.database import SessionLocal,engine
    from app.order_models import OrderChallenge,OrderEvent
    from app.services.order_security import now,digest,client_hash
    from starlette.requests import Request
    mode=os.environ.get('QA_MODE','on')
    session=request('/auth/login',{'account':'feature_qa_owner','password':os.environ['SUPERADMIN_PASSWORD']});owner=session['access_token']
    control='/admin/features/public-interactions'
    if mode=='off':
        request(control,{'enabled':False},owner,method='PUT')
        request('/lookup/public/receipt-scan',{'token':'fixture','visit_id':str(uuid.uuid4())},expected=503)
        assert request('/admin/orders',token=owner)['total']==1
        request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
        await engine.dispose();print('Candidate public feature off blocks receipt scans');return
    request('/lookup/public/receipt-scan',{'token':'fixture','visit_id':str(uuid.uuid4())},expected=503)
    request(control,{'enabled':True},owner,method='PUT')
    body={'request_key':str(uuid.uuid4()),'title':'Receipt isolated candidate','kind':'custom','delivery_mode':'shipping','customer_label':'QA','phone':'13812345678','total':'100.00'}
    row=request('/admin/orders',body,owner,expected=201);path='/admin/orders/'+row['id']
    row=request(path+'/events',{'request_key':str(uuid.uuid4()),'version':row['version'],'kind':'shipment','title':'Candidate shipment','text':'Synthetic','carrier':'sf','tracking_number':'SF123456789'},owner)
    _,header=request(path+'/receipt-card?format=svg',token=owner,raw=True)
    token=parse_qs(urlsplit(next(value for key,value in header.items() if key.lower()=='x-receipt-url')).fragment)['qr'][0]
    scan={'token':token,'visit_id':str(uuid.uuid4())}
    def scan_once():return request('/lookup/public/receipt-scan',scan)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:values=list(pool.map(lambda _:scan_once(),range(2)))
    assert all(x['recorded_visits']==1 for x in values),'Concurrent same visit counted twice'
    second=request('/lookup/public/receipt-scan',{**scan,'visit_id':str(uuid.uuid4())})
    assert second['previous_visits']==1 and second['recent'][0]['ip']=='127.0.*.*'
    assert '127.0.0.1' not in json.dumps(second) and 'token' not in second
    request('/lookup/public/confirm',{'request_key':str(uuid.uuid4()),'acknowledged':True},grant=token,expected=401)
    fake=Request({'type':'http','headers':[(b'user-agent',UA.encode())],'client':('127.0.0.1',1)})
    async def verify(suffix='5678'):
        ident=uuid.uuid4().hex
        async with SessionLocal() as db:
            db.add(OrderChallenge(id=ident,answer_hash=digest('captcha',ident+'ABCDE'),client_hash=client_hash(fake),expires_at=now()+timedelta(minutes=2)))
            await db.commit()
        return request('/lookup/public/verify-confirmation',{'number':row['number'],'suffix':suffix,'challenge_id':ident,'captcha':'ABCDE','visit_id':scan['visit_id']})
    verified=await verify();assert verified['state']=='pending';grant=verified['token']
    def submit(_):return request('/lookup/public/confirm',{'request_key':str(uuid.uuid4()),'acknowledged':True},grant=grant)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(submit,range(2)))
    assert sum(bool(x.get('already_confirmed')) for x in results)==1
    async with SessionLocal() as db:
        assert (await db.execute(select(func.count()).select_from(OrderEvent).where(OrderEvent.order_id==row['id'],OrderEvent.kind=='receipt'))).scalar_one()==1
    assert scan_once()['state']=='received'
    assert 'token' not in await verify()
    row=request(path,token=owner)
    row=request(path+'/events',{'request_key':str(uuid.uuid4()),'version':row['version'],'kind':'status','stage':'completed','title':'Completed','text':'Synthetic completed'},owner)
    assert scan_once()['state']=='completed'
    assert request(path+'/audit-export',token=owner)['integrity_valid']
    spec=importlib.util.spec_from_file_location('order_shortlink_probe','/tmp/order-shortlink-probe.py');probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    item={'id':'fixture-receipt','kind':'receipt','number':row['number'],'qr_hash':hashlib.sha256(token.encode()).hexdigest()}
    assert (await probe.probe([item],SessionLocal))[0]['active']
    # Access-version rotation must expire old receipt capabilities and their shortlinks.
    request(path,{**body,'request_key':str(uuid.uuid4()),'version':row['version'],'phone':'13812345679','query_enabled':True},owner,method='PUT')
    request('/lookup/public/receipt-scan',scan,expected=410)
    assert not (await probe.probe([item],SessionLocal))[0]['active']
    request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
    await engine.dispose()
    print('Candidate PostgreSQL: concurrent scan dedupe, masked history, phone/captcha, concurrent single receipt, terminal state, audit and shortlink version expiry passed')

asyncio.run(main())
