import asyncio
import base64
import io
import uuid
from datetime import timedelta
import pytest
from PIL import Image
from sqlalchemy import select
from tests.test_api import client,database,headers,login  # noqa: F401
from app.config import settings
from app.order_models import OrderRecord,OrderEvent,OrderAttachment,OrderQueryLog,OrderChallenge,OrderGrant,OrderAccessLink
from app.services import order_security as secure

BASE='/api/v1/admin/orders'
PUBLIC='/api/v1/lookup/public'

@pytest.fixture(autouse=True)
async def order_key(monkeypatch, database):
    monkeypatch.setattr(settings,'ORDER_DATA_KEY',base64.b64encode(b'o'*32).decode())
    # These regressions exercise explicitly enabled public order flows.
    from app.services.settings import set_setting
    async with database() as db:
        await set_setting(db, 'features.public_interactions', 'on')
        await db.commit()

async def create(client,owner,**extra):
    payload={'request_key':str(uuid.uuid4()),'title':'隔离定制订单','kind':'custom','customer_label':'示例客户','phone':'13812345678','total':'100.00','private_note':'内部备注不可公开','customer_summary':'已经确认需求',**extra}
    r=await client.post(BASE,headers=headers(owner),json=payload)
    assert r.status_code==201,r.text
    return r.json(),payload

async def authorize(client,number,monkeypatch,suffix='5678'):
    answers=[]
    monkeypatch.setattr(secure,'captcha_image',lambda code:answers.append(code) or 'test-image')
    c=await client.get(PUBLIC+'/challenge');assert c.status_code==200,c.text
    body={'number':number,'suffix':suffix,'challenge_id':c.json()['id'],'captcha':answers[-1]}
    result=await client.post(PUBLIC+'/query',json=body)
    return result,body

def event_body(order,**extra):
    return {'request_key':str(uuid.uuid4()),'version':order['version'],'title':'制作进展','text':'正在加工','kind':'progress',**extra}

async def enable_link(client,owner,order,**changes):
    result=await client.post(BASE+'/'+order['id']+'/link-policy',headers=headers(owner),json={
        'request_key':str(uuid.uuid4()),'version':order['version'],'enabled':True,'grace_hours':24,**changes})
    assert result.status_code==200,result.text
    return result.json()

async def issue_link(client,owner,order,**changes):
    result=await client.post(BASE+'/'+order['id']+'/access-links',headers=headers(owner),json={
        'request_key':str(uuid.uuid4()),'version':order['version'],'label':'发给客户',**changes})
    assert result.status_code==201,result.text
    return result.json()

async def test_reusable_links_minimal_data_revocation_and_audit(client,database,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    path=BASE+'/'+order['id']
    assert not order['link_enabled'] and order['link_grace_hours']==24
    assert (await client.post(path+'/access-links',headers=headers(owner),json={'request_key':str(uuid.uuid4()),'version':order['version']})).status_code==422
    order=await enable_link(client,owner,order)
    issued=await issue_link(client,owner,order);order=issued['order'];raw=issued['token']
    a=await client.post(PUBLIC+'/access',json={'token':raw});assert a.status_code==200,a.text
    b=await client.post(PUBLIC+'/access',json={'token':raw});assert b.status_code==200,b.text
    assert a.json()['token']!=b.json()['token'] and '13812345678' not in a.text
    async with database() as db:
        link=await db.get(OrderAccessLink,issued['link']['id'])
        assert link.token_hash!=raw and len(link.token_hash)==64 and link.use_count==2
        assert raw not in str((await db.execute(select(OrderQueryLog))).scalars().all())
    form,_=await authorize(client,order['number'],monkeypatch)
    r=await client.post(path+'/access-links/'+issued['link']['id']+'/revoke',headers=headers(owner),json={'version':order['version'],'request_key':str(uuid.uuid4())})
    assert r.status_code==200,r.text
    assert (await client.post(PUBLIC+'/access',json={'token':raw})).status_code==400
    assert (await client.get(PUBLIC+'/view?wait=0',headers={'X-Query-Token':a.json()['token']})).status_code==401
    assert (await client.get(PUBLIC+'/view?wait=0',headers={'X-Query-Token':form.json()['token']})).status_code==200
    logs=(await client.get(path+'/queries',headers=headers(owner))).json()
    assert any(x['result']=='link_authorized' for x in logs['items'])
    assert (await client.get(path+'/audit-export',headers=headers(owner))).json()['integrity_valid']

async def test_link_terminal_cutoff_independent_form_and_reopen(client,database,monkeypatch):
    from app.services import orders as service
    owner=await login(client);order,_=await create(client,owner)
    order=await enable_link(client,owner,order);issued=await issue_link(client,owner,order);order=issued['order']
    ended=(await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(order,kind='status',stage='completed'))).json()
    assert secure.utc(__import__('datetime').datetime.fromisoformat(ended['link_cutoff']))-secure.utc(__import__('datetime').datetime.fromisoformat(ended['closed_at']))==timedelta(hours=24)
    later=(await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(ended))).json()
    assert later['closed_at']==ended['closed_at'] and later['link_cutoff']==ended['link_cutoff']
    monkeypatch.setattr(service,'now',lambda:secure.now()+timedelta(hours=25))
    assert (await client.post(PUBLIC+'/access',json={'token':issued['token']})).status_code==400
    result,_=await authorize(client,order['number'],monkeypatch);assert result.status_code==200,result.text
    monkeypatch.setattr(service,'now',secure.now)
    reopened=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(later,kind='status',stage='in_progress'))
    assert reopened.status_code==200,reopened.text
    assert reopened.json()['closed_at'] is None and reopened.json()['link_version']>later['link_version']
    assert (await client.post(PUBLIC+'/access',json={'token':issued['token']})).status_code==400

async def test_link_policy_reset_fixed_expiry_and_only_owner(client,database):
    owner=await login(client);order,_=await create(client,owner)
    manager=await login(client,'manager')
    assert (await client.get(BASE+'/'+order['id']+'/access-links',headers=headers(manager))).status_code==403
    order=await enable_link(client,owner,order)
    issued=await issue_link(client,owner,order,expires_at=(secure.now()+timedelta(minutes=1)).isoformat());order=issued['order']
    opened=await client.post(PUBLIC+'/access',json={'token':issued['token']});assert opened.status_code==200
    assert secure.utc(__import__('datetime').datetime.fromisoformat(opened.json()['expires_at']))<secure.now()+timedelta(minutes=2)
    order=await enable_link(client,owner,order,enabled=False)
    assert (await client.get(PUBLIC+'/view?wait=0',headers={'X-Query-Token':opened.json()['token']})).status_code==401
    order=await enable_link(client,owner,order)
    assert (await client.post(PUBLIC+'/access',json={'token':issued['token']})).status_code==400
    fresh=await issue_link(client,owner,order)
    async with database() as db:
        row=await db.get(OrderAccessLink,fresh['link']['id']);row.expires_at=secure.now()-timedelta(seconds=1);await db.commit()
    assert (await client.post(PUBLIC+'/access',json={'token':fresh['token']})).status_code==400

async def test_numeric_number_collision_retry_and_flexible_entry(client,database,monkeypatch):
    from app.services import orders as service
    owner=await login(client);first,_=await create(client,owner)
    values=iter([first['number'],'9876543210'])
    monkeypatch.setattr(service,'new_number',lambda:next(values))
    second,_=await create(client,owner)
    assert second['number']=='9876543210'
    r,_=await authorize(client,' 98765 - 43210 ',monkeypatch)
    assert r.status_code==200,r.text
    # Legacy issued IDs stay usable after switching the generation rule.
    old='H261022-ABCDEF12345678901234'
    async with database() as db:
        row=await db.get(OrderRecord,first['id']);row.number=old;row.suffix_hash=secure.digest('phone-suffix',old+'5678');await db.commit()
    r,_=await authorize(client,old.lower(),monkeypatch)
    assert r.status_code==200,r.text

async def test_owner_only_and_missing_key(client,monkeypatch):
    assert (await client.get(BASE)).status_code==401
    for name in ('member','manager'):
        user=await login(client,name)
        assert (await client.get(BASE,headers=headers(user))).status_code==403
        assert (await client.post(BASE,headers=headers(user),json={})).status_code in (403,422)
    owner=await login(client)
    monkeypatch.setattr(settings,'ORDER_DATA_KEY','')
    assert (await client.get(BASE,headers=headers(owner))).status_code==503
    assert (await client.get(PUBLIC+'/challenge')).status_code==503

async def test_random_number_encryption_idempotency_and_public_minimization(client,database,monkeypatch):
    owner=await login(client);order,body=await create(client,owner)
    repeated=await client.post(BASE,headers=headers(owner),json=body)
    assert repeated.json()['id']==order['id']
    assert (await client.post(BASE,headers=headers(owner),json={**body,'title':'different'})).status_code==409
    other,_=await create(client,owner)
    assert other['number']!=order['number'] and len(order['number'])==10 and order['number'].isascii() and order['number'].isdigit()
    async with database() as db:
        stored=await db.get(OrderRecord,order['id'])
        assert b'13812345678' not in stored.private_cipher
        assert stored.suffix_hash!='5678' and len(stored.suffix_hash)==64
    r,_=await authorize(client,order['number'],monkeypatch);assert r.status_code==200,r.text
    view=r.json()['order']
    assert view['number']==order['number'] and view['events'][0]['payload']['text']=='已经确认需求'
    text=str(view)
    for secret in ('13812345678','示例客户','内部备注不可公开','actor_uid','actor_ip','private_cipher','suffix_hash'):
        assert secret not in text
    assert 'no-store' in r.headers['cache-control']
    assert (await client.post(PUBLIC+'/payment-intents')).status_code==404


async def test_lookup_namespace_retires_legacy_public_paths(client):
    capabilities=await client.get(PUBLIC+'/capabilities')
    assert capabilities.status_code==200
    assert capabilities.json()['query_requires'][0]=='record_number'
    assert capabilities.json()['confirmation_requires_explicit_acknowledgement'] is True
    for method,path in [('GET','challenge'),('POST','query'),('POST','access'),('POST','receipt-verify'),('POST','confirm-receipt')]:
        assert (await client.request(method,'/api/v1/orders/public/'+path,json={} if method=='POST' else None)).status_code==404

async def test_one_use_captcha_uniform_denial_and_query_audit(client,database,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    denied,body=await authorize(client,order['number'],monkeypatch,suffix='0000')
    assert denied.status_code==400
    # A solved captcha cannot be used for a second suffix attempt.
    replay=await client.post(PUBLIC+'/query',json={**body,'suffix':'5678'})
    assert replay.status_code==400 and replay.json()==denied.json()
    unknown,_=await authorize(client,'UNKNOWN-NUMBER',monkeypatch)
    assert unknown.status_code==400 and unknown.json()==denied.json()
    valid,_=await authorize(client,order['number'],monkeypatch);assert valid.status_code==200
    async with database() as db:
        logs=(await db.execute(select(OrderQueryLog))).scalars().all()
        assert len(logs)==4 and sum(r.result=='authorized' for r in logs)==1
        assert all(len(r.subject_hash)==64 for r in logs)
    assert (await client.get(PUBLIC+'/view',headers={'X-Query-Token':valid.json()['token'],'User-Agent':'another-device'})).status_code==401

async def test_captcha_expiry_and_rate_limit(client,database,monkeypatch):
    answers=[];monkeypatch.setattr(secure,'captcha_image',lambda code:answers.append(code) or 'test-image')
    result=(await client.get(PUBLIC+'/challenge')).json()
    async with database() as db:
        row=await db.get(OrderChallenge,result['id']);row.expires_at=secure.now()-timedelta(seconds=1);await db.commit()
    r=await client.post(PUBLIC+'/query',json={'number':'unknown','suffix':'5678','challenge_id':result['id'],'captcha':answers[-1]})
    assert r.status_code==400
    for _ in range(29):assert (await client.get(PUBLIC+'/challenge')).status_code==200
    assert (await client.get(PUBLIC+'/challenge')).status_code==429

async def test_progress_correction_conflict_real_time_and_integrity(client,database,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    authorized,_=await authorize(client,order['number'],monkeypatch);token=authorized.json()['token']
    body=event_body(order,stage='in_progress',kind='status')
    waiting=asyncio.create_task(client.get(PUBLIC+'/view',params={'version':order['version'],'wait':3},headers={'X-Query-Token':token}))
    await asyncio.sleep(.15)
    r=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=body);assert r.status_code==200,r.text
    fresh=r.json();view=await asyncio.wait_for(waiting,4)
    assert view.json()['changed'] and view.json()['order']['stage']=='in_progress'
    replay=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=body)
    assert replay.status_code==200 and replay.json()['version']==fresh['version']
    assert (await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(order))).status_code==409
    correction=event_body(fresh,kind='correction',corrects_id=fresh['events'][0]['id'],text='补充：加工将在明天完成')
    result=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=correction)
    assert result.status_code==200 and len(result.json()['events'])==3
    exported=await client.get(BASE+'/'+order['id']+'/audit-export',headers=headers(owner));assert exported.json()['integrity_valid']
    async with database() as db:
        event=await db.get(OrderEvent,fresh['events'][0]['id']);event.actor_name='tampered';await db.commit()
    assert not (await client.get(BASE+'/'+order['id']+'/audit-export',headers=headers(owner))).json()['integrity_valid']

async def test_payment_refund_and_void_keep_history(client,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    body={'version':order['version'],'request_key':str(uuid.uuid4()),'direction':'received','amount':'40.01','note':'定金手工登记','channel':'wechat'}
    r=await client.post(BASE+'/'+order['id']+'/payments',headers=headers(owner),json=body);assert r.status_code==200,r.text
    order=r.json();payment=order['payments'][0]
    assert order['net_cents']==4001
    assert (await client.post(BASE+'/'+order['id']+'/payments',headers=headers(owner),json=body)).json()['net_cents']==4001
    assert (await client.post(BASE+'/'+order['id']+'/payments',headers=headers(owner),json={**body,'request_key':str(uuid.uuid4()),'version':order['version'],'amount':'100.00'})).status_code==422
    refund={**body,'version':order['version'],'request_key':str(uuid.uuid4()),'direction':'refund','amount':'10.00','note':'已退部分定金'}
    r=await client.post(BASE+'/'+order['id']+'/payments',headers=headers(owner),json=refund);assert r.status_code==200;rorder=r.json()
    assert rorder['net_cents']==3001
    invalid=await client.post(BASE+'/'+order['id']+'/payments/'+payment['id']+'/void',headers=headers(owner),json={'version':rorder['version'],'request_key':str(uuid.uuid4()),'reason':'错误记录冲销'})
    assert invalid.status_code==422
    refund_payment=next(p for p in rorder['payments'] if p['direction']=='refund')
    voided=await client.post(BASE+'/'+order['id']+'/payments/'+refund_payment['id']+'/void',headers=headers(owner),json={'version':rorder['version'],'request_key':str(uuid.uuid4()),'reason':'退款登记错误，保留冲销痕迹'})
    assert voided.status_code==200 and voided.json()['net_cents']==4001 and len(voided.json()['payments'])==2
    view,_=await authorize(client,order['number'],monkeypatch)
    assert view.json()['order']['payments']==[{'direction':'received','amount_cents':4001,'occurred_at':payment['occurred_at']}]

async def test_private_images_original_hash_public_opt_in_and_cross_order(client,database,monkeypatch):
    owner=await login(client);order,_=await create(client,owner);other,_=await create(client,owner)
    image=io.BytesIO();Image.new('RGB',(40,40),'red').save(image,'PNG');raw=image.getvalue()
    url=BASE+'/'+order['id']
    async def upload(purpose,version):
        return await client.post(url+'/attachments',headers=headers(owner),data={'version':version,'request_key':str(uuid.uuid4()),'purpose':purpose,'label':'隔离图片'},files={'file':('proof.png',raw,'image/png')})
    result=await upload('payment',order['version']);assert result.status_code==200,result.text;order=result.json();proof=order['attachments'][0]
    result=await upload('progress',order['version']);assert result.status_code==200;order=result.json();picture=next(p for p in order['attachments'] if p['purpose']=='progress')
    original=await client.get(url+'/images/'+proof['id']+'?original=true',headers=headers(owner));assert original.content==raw
    async with database() as db:
        stored=await db.get(OrderAttachment,proof['id']);assert stored.original_cipher!=raw and raw not in stored.original_cipher
    authorization,_=await authorize(client,order['number'],monkeypatch);token=authorization.json()['token'];hdr={'X-Query-Token':token}
    assert (await client.get(PUBLIC+'/images/'+proof['id'],headers=hdr)).status_code==404
    assert (await client.get(PUBLIC+'/images/'+picture['id'],headers=hdr)).status_code==404
    shared=await client.post(url+'/events',headers=headers(owner),json=event_body(order,attachment_ids=[picture['id']]));assert shared.status_code==200
    public=await client.get(PUBLIC+'/images/'+picture['id'],headers=hdr);assert public.status_code==200 and public.headers['content-type']=='image/webp'
    othergrant,_=await authorize(client,other['number'],monkeypatch)
    assert (await client.get(PUBLIC+'/images/'+picture['id'],headers={'X-Query-Token':othergrant.json()['token']})).status_code==404
    invalid=await client.post(url+'/attachments',headers=headers(owner),data={'version':shared.json()['version'],'request_key':str(uuid.uuid4()),'purpose':'progress'},files={'file':('evil.svg',b'<svg onload="alert(1)"></svg>','image/svg+xml')})
    assert invalid.status_code==422

async def test_query_disable_expires_existing_grants_and_shipping_rules(client,monkeypatch):
    owner=await login(client);order,body=await create(client,owner)
    authorization,_=await authorize(client,order['number'],monkeypatch);hdr={'X-Query-Token':authorization.json()['token']}
    edit={**body,'version':order['version'],'request_key':str(uuid.uuid4()),'query_enabled':False}
    result=await client.put(BASE+'/'+order['id'],headers=headers(owner),json=edit);assert result.status_code==200
    assert (await client.get(PUBLIC+'/view',headers=hdr)).status_code==401
    assert (await authorize(client,order['number'],monkeypatch))[0].status_code==400
    service,_=await create(client,owner,kind='service')
    r=await client.post(BASE+'/'+service['id']+'/events',headers=headers(owner),json=event_body(service,kind='shipment',carrier='sf',tracking_number='SF123456789'))
    assert r.status_code==422
    order=result.json()
    r=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(order,kind='shipment',carrier='sf',tracking_number='SF123456789'))
    assert r.status_code==200 and r.json()['stage']=='shipped'

def test_crypto_aad_tampering_and_captcha_bytes():
    value=secure.encrypt(b'private','example:1')
    assert secure.decrypt(value,'example:1')==b'private'
    from fastapi import HTTPException
    with pytest.raises(HTTPException):secure.decrypt(value,'example:2')
    image=secure.captcha_image('A2B3C');assert image.startswith('data:image/png;base64,')
    with Image.open(io.BytesIO(base64.b64decode(image.split(',',1)[1]))) as picture:assert picture.size==(210,70)
