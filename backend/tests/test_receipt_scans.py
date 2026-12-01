import uuid
from urllib.parse import parse_qs, urlsplit
from sqlalchemy import select, func
from tests.test_order_workspace import client, database, order_key, create, event_body, BASE, PUBLIC, verify_receipt  # noqa: F401
from tests.test_api import headers, login
from app.order_models import OrderEvent, OrderRecord, OrderQueryLog, OrderGrant
from app.services import order_receipt as receipt


async def shipped(client):
    owner=await login(client);order,_=await create(client,owner)
    result=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(order,kind='shipment',carrier='sf',tracking_number='SF123456789'))
    assert result.status_code==200
    card=await client.get(BASE+'/'+order['id']+'/receipt-card?format=svg',headers=headers(owner))
    assert card.status_code==200
    params=parse_qs(urlsplit(card.headers['x-receipt-url']).fragment)
    return owner,result.json(),params['qr'][0]


async def test_scan_history_is_repeated_idempotent_masked_and_not_an_order_grant(client,database,monkeypatch):
    _,order,token=await shipped(client)
    monkeypatch.setattr(receipt,'lookup',lambda ip:{'label':'测试省 · 测试市','source':'ip2region'})
    body={'token':token,'visit_id':str(uuid.uuid4())}
    first=await client.post(PUBLIC+'/receipt-scan',json=body,headers={'X-Real-IP':'203.0.113.17'})
    assert first.status_code==200,first.text
    assert first.json()['recorded_visits']==1 and first.json()['previous_visits']==0
    again=await client.post(PUBLIC+'/receipt-scan',json=body)
    assert again.json()['recorded_visits']==1
    second=await client.post(PUBLIC+'/receipt-scan',json={**body,'visit_id':str(uuid.uuid4())})
    value=second.json();assert value['previous_visits']==1 and len(value['recent'])==1
    assert value['recent'][0]['ip']=='203.0.*.*' and value['recent'][0]['region']=='测试省 · 测试市'
    assert '203.0.113.17' not in second.text and 'token' not in value and 'order' not in value
    assert value['state']=='pending'
    async with database() as db:
        assert (await db.execute(select(func.count()).select_from(OrderGrant))).scalar_one()==0
        assert (await db.get(OrderRecord,order['id'])).stage=='shipped'
    assert (await client.post(PUBLIC+'/confirm',json={'request_key':str(uuid.uuid4()),'acknowledged':True},headers={'X-Query-Token':token})).status_code==401


async def test_finished_receipt_immediately_blocks_new_forms_and_duplicate_events(client,database,monkeypatch):
    _,order,token=await shipped(client)
    grant=(await verify_receipt(client,order['number'],monkeypatch)).json()
    auth={'X-Query-Token':grant['token']}
    first=await client.post(PUBLIC+'/confirm',headers=auth,json={'request_key':str(uuid.uuid4()),'acknowledged':True})
    assert first.status_code==200 and first.json()['state']=='received'
    duplicate=await client.post(PUBLIC+'/confirm',headers=auth,json={'request_key':str(uuid.uuid4()),'acknowledged':True})
    assert duplicate.json()['already_confirmed'] is True
    scanned=await client.post(PUBLIC+'/receipt-scan',json={'token':token,'visit_id':str(uuid.uuid4())})
    assert scanned.json()['state']=='received' and scanned.json()['confirmed_at']
    verified=await verify_receipt(client,order['number'],monkeypatch)
    assert verified.json()['state']=='received' and 'token' not in verified.json()
    async with database() as db:
        assert (await db.execute(select(func.count()).select_from(OrderEvent).where(OrderEvent.order_id==order['id'],OrderEvent.kind=='receipt'))).scalar_one()==1


async def test_manual_received_completed_cancelled_do_not_create_new_receipt(client,database,monkeypatch):
    _,order,token=await shipped(client)
    grant=(await verify_receipt(client,order['number'],monkeypatch)).json()['token']
    for stage in ('received','completed','cancelled'):
        async with database() as db:
            row=await db.get(OrderRecord,order['id']);row.stage=stage;await db.commit()
        value=(await client.post(PUBLIC+'/receipt-scan',json={'token':token,'visit_id':str(uuid.uuid4())})).json()
        assert value['state']==stage and value['confirmed_at'] is None
        response=await client.post(PUBLIC+'/confirm',headers={'X-Query-Token':grant},json={'request_key':str(uuid.uuid4()),'acknowledged':True})
        if stage=='cancelled':assert response.status_code==409
        else:assert response.status_code==200 and response.json()['already_confirmed']
    async with database() as db:
        assert (await db.execute(select(func.count()).select_from(OrderEvent).where(OrderEvent.kind=='receipt'))).scalar_one()==0


async def test_scan_capability_is_unforgeable_revocable_and_bounded(client,database):
    _,order,token=await shipped(client)
    for bad in ('rc_wrong',token[:-1]+('a' if token[-1]!='a' else 'b')):
        assert (await client.post(PUBLIC+'/receipt-scan',json={'token':bad,'visit_id':str(uuid.uuid4())})).status_code==410
    assert (await client.post(PUBLIC+'/receipt-scan',json={'token':token,'visit_id':'not-a-uuid'})).status_code==422
    async with database() as db:
        row=await db.get(OrderRecord,order['id']);row.access_version+=1;await db.commit()
    assert (await client.post(PUBLIC+'/receipt-scan',json={'token':token,'visit_id':str(uuid.uuid4())})).status_code==410
    async with database() as db:
        row=await db.get(OrderRecord,order['id']);fresh=receipt.qr_token(row);row.query_enabled=False;await db.commit()
    assert (await client.post(PUBLIC+'/receipt-scan',json={'token':fresh,'visit_id':str(uuid.uuid4())})).status_code==410
    async with database() as db:
        assert (await db.execute(select(func.count()).select_from(OrderQueryLog).where(OrderQueryLog.result=='receipt_scan'))).scalar_one()==0
