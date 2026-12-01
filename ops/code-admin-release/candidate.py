"""Only run inside the synthetic, isolated candidate backend (never production)."""
import json, os, urllib.request, urllib.error, uuid
assert os.environ.get('SUPERADMIN_USERNAME') == 'feature_qa_owner'
assert '@pg:5432/feature_qa' in os.environ['DATABASE_URL']
BASE = 'http://127.0.0.1:8000/api/v1'
def request(path, body=None, token=None, method=None, expected=200):
    headers={'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+path, data=json.dumps(body).encode() if body is not None else None,
                               method=method or ('POST' if body is not None else 'GET'), headers=headers)
    try:
        r=urllib.request.urlopen(req,timeout=15); code=r.status; data=r.read()
    except urllib.error.HTTPError as e:
        code=e.code; data=e.read()
    assert code==expected,(path,code)
    return json.loads(data) if data else None

mode=os.environ.get('QA_MODE','off')
session=request('/auth/login', {'account':'feature_qa_owner','password':os.environ['SUPERADMIN_PASSWORD']})
token=session['access_token']
control='/admin/features/public-interactions'
if mode=='on':
    assert not request('/system/site')['public_interactions_enabled']
    request('/system/interactive-gate',expected=403)
    for method,path in [('GET','capabilities'),('GET','challenge'),('POST','query'),('POST','access'),('POST','verify-confirmation'),('GET','view'),('GET','images/example'),('POST','confirm')]:
        request('/lookup/public/'+path,method=method,expected=503)
    request(control,{'enabled':True},method='PUT',expected=401)
    request('/admin/users',{'username':'feature_qa_member','password':os.environ['SUPERADMIN_PASSWORD'],'role':'user'},token=token,expected=201)
    member=request('/auth/login',{'account':'feature_qa_member','password':os.environ['SUPERADMIN_PASSWORD']})
    request(control,{'enabled':True},token=member['access_token'],method='PUT',expected=403)
    order=request('/admin/orders',{'request_key':str(uuid.uuid4()),'title':'Isolated QA record','kind':'custom','customer_label':'QA','phone':'13812345678','total':'100.00','private_note':'Synthetic candidate data','customer_summary':'QA'},token=token,expected=201)
    assert request('/admin/orders/'+order['id']+'/audit-export',token=token)['integrity_valid']
    request(control,{'enabled':True},token=token,method='PUT')
    request('/system/interactive-gate',expected=204)
    request('/lookup/public/challenge')
    assert request('/system/site')['public_interactions_enabled']
    request('/auth/logout',{'refresh_token':member['refresh_token']},expected=204)
else:
    request(control,{'enabled':False},token=token,method='PUT')
    request('/system/interactive-gate',expected=403)
    request('/lookup/public/capabilities',expected=503)
    orders=request('/admin/orders',token=token)
    assert orders['total']==1
    assert request('/admin/orders/'+orders['items'][0]['id']+'/audit-export',token=token)['integrity_valid']

if mode=='on':
    prefix='/admin/code'
    request(prefix+'/entries',expected=401)
    # member was logged out above; use a fresh synthetic ordinary session.
    ordinary=request('/auth/login',{'account':'feature_qa_member','password':os.environ['SUPERADMIN_PASSWORD']})
    request(prefix+'/entries',token=ordinary['access_token'],expected=403)
    payload={'slug':'isolated-code','category':'C/QA','content':{'title':'Synthetic source','files':[{'path':'main.c','content':'int main(void){return 0;}'}],'main_file':'main.c'}}
    import io,base64
    from PIL import Image
    out=io.BytesIO();Image.new('RGB',(2,2),'navy').save(out,format='WEBP')
    image={'id':str(uuid.uuid4()),'alt':'Synthetic fixture','data':base64.b64encode(out.getvalue()).decode()}
    payload['content'].update(languages=['C','Python'],platforms=['STM32'],target='STM32F103',images=[image],videos=[{'title':'Demo','url':'https://www.bilibili.com/video/example'}])
    payload['content']['files'].append({'path':'board.ioc','content':'Mcu.Name=STM32F103'})
    created=request(prefix+'/entries',payload,token=token,expected=201)
    ident=created['id']
    request('/code/entries/isolated-code',expected=404)
    published=request(prefix+'/entries/'+ident+'/state/publish',{'lock':created['lock']},token=token)
    detail=request('/code/entries/isolated-code');assert detail['version']==1
    assert detail['languages']==['C','Python'] and detail['platforms']==['STM32']
    assert 'data' not in detail['images'][0]
    with urllib.request.urlopen('http://127.0.0.1:8000'+detail['images'][0]['url'],timeout=10) as pic:
        assert pic.headers['Content-Type']=='image/webp' and pic.read()==out.getvalue()
    payload['lock']=published['lock'];payload['content']['title']='Unpublished change'
    saved=request(prefix+'/entries/'+ident,payload,token=token,method='PUT')
    request(prefix+'/entries/'+ident,payload,token=token,method='PUT',expected=409)
    assert request('/code/entries/isolated-code')['title']=='Synthetic source'
    event={'event_id':str(uuid.uuid4()),'revision':1,'kind':'copy'}
    # QA has VISIT_LOG_ENABLED=false: no optional counts should be written.
    request('/code/entries/isolated-code/events',event,expected=204)
    assert request(prefix+'/stats?ident='+ident,token=token)['totals']['copy']==0
    with urllib.request.urlopen(BASE+'/code/entries/isolated-code/download',timeout=15) as response:
        assert response.read().startswith(b'PK')
    assert request(prefix+'/stats?ident='+ident,token=token)['totals']['download']==1
    # Exercise PostgreSQL upsert and receipt idempotency in this isolated QA DB.
    import asyncio
    async def metrics_check():
        from app.database import SessionLocal,engine
        from app.services.code_library import entry,metric
        async with SessionLocal() as db:
            obj=await entry(db,ident)
            event_id=str(uuid.uuid4())
            assert await metric(db,obj,1,'copy','',event_id)
            assert not await metric(db,obj,1,'copy','',event_id)
            await db.commit()
        await engine.dispose()
    asyncio.run(metrics_check())
    assert request(prefix+'/stats?ident='+ident,token=token)['totals']['copy']==1
    published=request(prefix+'/entries/'+ident+'/state/publish',{'lock':saved['lock']},token=token)
    assert request('/code/entries/isolated-code?v=1')['title']=='Synthetic source'
    assert request('/code/entries/isolated-code')['title']=='Unpublished change'
    request(prefix+'/entries/'+ident+'/state/withdraw',{'lock':published['lock']},token=token)
    request('/code/entries/isolated-code/download',expected=404)
    request('/code/entries/isolated-code/images/'+image['id']+'?v=1',expected=404)
    request('/auth/logout',{'refresh_token':ordinary['refresh_token']},expected=204)
    print('Isolated PostgreSQL code roles, immutable revisions, edit conflict, optional statistics and withdrawal passed')

request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
print('Isolated PostgreSQL permissions, feature '+mode+', order encryption/audit and session checks passed')
