import base64,uuid,io
from datetime import datetime,timezone
import pytest
from PIL import Image
from sqlalchemy import select
from tests.test_orders import client,database,order_key,create,authorize,event_body,enable_link,issue_link,BASE,PUBLIC  # noqa: F401
from tests.test_api import login,headers
from app.services import order_security as secure
from app.order_models import OrderEvent,OrderArchive,OrderGrant

async def verify_receipt(client,number,monkeypatch,suffix='5678'):
    answers=[];monkeypatch.setattr(secure,'captcha_image',lambda code:answers.append(code) or 'test-image')
    c=(await client.get(PUBLIC+'/challenge')).json()
    return await client.post(PUBLIC+'/verify-confirmation',json={'number':number,'suffix':suffix,'challenge_id':c['id'],'captcha':answers[-1]})

async def test_receipt_requires_fresh_phone_captcha_and_shipped_then_idempotent(client,database,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    ordinary,_=await authorize(client,order['number'],monkeypatch)
    body={'request_key':str(uuid.uuid4()),'acknowledged':True}
    assert (await client.post(PUBLIC+'/confirm',json=body,headers={'X-Query-Token':ordinary.json()['token']})).status_code==403
    verified=await verify_receipt(client,order['number'],monkeypatch);assert verified.status_code==200
    assert 'order' not in verified.json() and 'total_cents' not in verified.text
    receipt_headers={'X-Query-Token':verified.json()['token']}
    assert (await client.get(PUBLIC+'/view?wait=0',headers=receipt_headers)).status_code==403
    assert (await client.post(PUBLIC+'/confirm',json=body,headers=receipt_headers)).status_code==422
    sent=await client.post(BASE+'/'+order['id']+'/events',headers=headers(owner),json=event_body(order,kind='shipment',carrier='sf',tracking_number='SF123456789'))
    assert sent.status_code==200,sent.text
    assert (await client.post(PUBLIC+'/confirm',json={**body,'acknowledged':False},headers=receipt_headers)).status_code==422
    result=await client.post(PUBLIC+'/confirm',json=body,headers=receipt_headers)
    assert result.status_code==200,result.text
    assert result.json()['stage']=='received' and 'order' not in result.json()
    assert (await client.get(BASE+'/'+order['id'],headers=headers(owner))).json()['net_cents']==0
    assert (await client.post(PUBLIC+'/confirm',json=body,headers=receipt_headers)).status_code==200
    async with database() as db:
        events=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==order['id'],OrderEvent.kind=='receipt'))).scalars().all()
        assert len(events)==1 and events[0].actor_name=='客户确认收货'
    assert (await client.get(BASE+'/'+order['id']+'/audit-export',headers=headers(owner))).json()['integrity_valid']

async def test_archived_orders_filter_lock_restore_and_integrity(client,monkeypatch,database):
    owner=await login(client);order,_=await create(client,owner);path=BASE+'/'+order['id']
    request={'request_key':str(uuid.uuid4()),'version':order['version'],'archived':True,'reason':'已完成归档'}
    assert (await client.post(path+'/archive',headers=headers(owner),json=request)).status_code==422
    order=(await client.post(path+'/events',headers=headers(owner),json=event_body(order,kind='status',stage='completed'))).json()
    result=await client.post(path+'/archive',headers=headers(owner),json={**request,'version':order['version']});assert result.status_code==200,result.text
    order=result.json();assert order['archived']
    assert (await client.get(BASE,headers=headers(owner))).json()['total']==0
    assert (await client.get(BASE+'?archived=true',headers=headers(owner))).json()['total']==1
    assert (await client.post(path+'/events',headers=headers(owner),json=event_body(order))).status_code==409
    assert (await authorize(client,order['number'],monkeypatch))[0].status_code==200
    assert (await client.get(path+'/audit-export',headers=headers(owner))).json()['integrity_valid']
    result=await client.post(path+'/archive',headers=headers(owner),json={'request_key':str(uuid.uuid4()),'version':order['version'],'archived':False,'reason':'恢复'});assert result.status_code==200,result.text
    assert not result.json()['archived']
    assert (await client.get(path+'/audit-export',headers=headers(owner))).json()['integrity_valid']

async def test_branded_exports_scopes_csv_formula_and_qr_cards(client,database):
    from pypdf import PdfReader
    owner=await login(client);order,_=await create(client,owner,title='=危险公式与中文订单');path=BASE+'/'+order['id']
    customer=await client.get(path+'/export?format=json',headers=headers(owner));assert customer.status_code==200,customer.text
    assert '内部备注不可公开' not in customer.text and '13812345678' not in customer.text
    internal=await client.get(path+'/export?format=json&scope=internal',headers=headers(owner));assert '内部备注不可公开' in internal.text
    csv=await client.get(path+'/export?format=csv',headers=headers(owner));assert csv.status_code==200
    assert "'=危险公式" in csv.content.decode('utf-8-sig')
    pdf=await client.get(path+'/export?format=pdf',headers=headers(owner));assert pdf.status_code==200,pdf.text[:100]
    reader=PdfReader(io.BytesIO(pdf.content));text=''.join(page.extract_text() for page in reader.pages)
    assert 'Harness' in text and order['number'] in text and '危险公式与中文订单' in text
    assert '内部备注不可公开' not in text
    svg=await client.get(path+'/receipt-card?format=svg',headers=headers(owner));assert svg.status_code==200 and b'<svg' in svg.content
    from urllib.parse import urlsplit, parse_qs
    params=parse_qs(urlsplit(svg.headers['x-receipt-url']).fragment)
    assert params['ref']==[order['number']] and params['qr'][0].startswith('rc_')
    label=await client.get(path+'/receipt-card?format=pdf',headers=headers(owner));assert label.status_code==200
    assert '扫码确认收货' in PdfReader(io.BytesIO(label.content)).metadata.title
    manager=await login(client,'manager');assert (await client.get(path+'/export',headers=headers(manager))).status_code==403

async def test_query_summary_does_not_fabricate_private_ip_location(client,monkeypatch):
    owner=await login(client);order,_=await create(client,owner)
    await authorize(client,order['number'],monkeypatch)
    rows=(await client.get(BASE+'/'+order['id']+'/queries',headers=headers(owner))).json()['items']
    assert rows[0]['network_kind']=='private' and '无法确定地区' in rows[0]['region_label']
    assert 'device_label' in rows[0] and 'device' in rows[0]

async def test_other_order_delivery_modes_and_progress_milestone(client):
    owner=await login(client)
    order,_=await create(client,owner,kind='other',delivery_mode='digital')
    assert order['delivery_mode']=='digital'
    path=BASE+'/'+order['id']
    result=await client.post(path+'/events',headers=headers(owner),json=event_body(order,stage='in_progress'))
    assert result.status_code==200,result.text
    order=result.json();assert order['stage']=='in_progress'
    assert (await client.post(path+'/events',headers=headers(owner),json=event_body(order,kind='shipment',carrier='sf',tracking_number='SF12345678'))).status_code==422
    result=await client.post(path+'/events',headers=headers(owner),json=event_body(order,kind='status',stage='delivered'))
    assert result.status_code==200 and result.json()['stage_label']=='已交付'
    assert (await client.get(path+'/receipt-card',headers=headers(owner))).status_code==422
    physical,_=await create(client,owner)
    result=await client.post(BASE+'/'+physical['id']+'/events',headers=headers(owner),json=event_body(physical,kind='shipment',carrier='sf',tracking_number='SF12345678'))
    assert result.status_code==200 and result.json()['events'][0]['payload']['stage']=='shipped'
