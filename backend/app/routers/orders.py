import asyncio
import hashlib
import hmac
import re
from datetime import timedelta
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from ..config import settings
from ..database import get_db
from ..deps import require_roles
from ..order_models import OrderRecord, OrderEvent, OrderPayment, OrderAttachment, OrderGrant, OrderAccessLink, OrderQueryLog, OrderStorage, OrderArchive, ident
from ..order_schemas import OrderCreate, OrderEdit, EventAdd, PaymentAdd, VoidPayment, QueryInput, LinkPolicy, LinkIssue, LinkRedeem, Mutation, ArchiveChange, ReceiptConfirmation, ReceiptScan, ReceiptVerify
from ..services import orders as service
from ..services import order_receipt as receipt
from ..services.client import client_ip
from ..services.client import parse_device
from ..services.geolocation import lookup
from ..services.order_security import (challenge, client_hash, consume_challenge, data_key, decrypt, digest, encrypt,
    fingerprint, now, rate, seal, signals, unseal, utc)

router=APIRouter(tags=['orders'])
owner=require_roles('super_admin')
export_slot=asyncio.Semaphore(1)

def private_response(response):
    response.headers['Cache-Control']='private, no-store'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Content-Type-Options']='nosniff'

async def log_query(db,request,number,result,order_id=None):
    db.add(OrderQueryLog(order_id=order_id,subject_hash=digest('query-subject',number),result=result,
        ip=client_ip(request),device=request.headers.get('user-agent','')[:200]))

def query_entry(row):
    region=lookup(row.ip)
    device=parse_device(row.device)
    if 'micromessenger' in row.device.lower():device=device.split(' · ')[0]+' · 微信内置浏览器'
    return {'result':row.result,'ip':row.ip,'device':row.device,'device_label':device,
        'region_label':'代理或内网地址 · 无法确定地区' if region['source']=='reserved' else region['label'],
        'network_kind':'private' if region['source']=='reserved' else 'public','created_at':utc(row.created_at)}

async def granted(db, request, token):
    if not token or len(token)>128:raise HTTPException(401,'查询已过期，请重新校验')
    key=hashlib.sha256(token.encode()).hexdigest()
    grant=await db.get(OrderGrant,key)
    if not grant or utc(grant.expires_at)<=now() or grant.client_hash!=client_hash(request):raise HTTPException(401,'查询已过期，请重新校验')
    row=await db.get(OrderRecord,grant.order_id,populate_existing=True)
    if not row:raise HTTPException(401,'信息查询已失效')
    if grant.channel=='link':
        if not service.link_open(row) or grant.link_version!=row.link_version:raise HTTPException(401,'专用链接通道已关闭，可使用编号和后四位常规查询')
        link=await db.get(OrderAccessLink,grant.link_id,populate_existing=True) if grant.link_id else None
        if not link or link.revoked or (link.expires_at and utc(link.expires_at)<=now()):raise HTTPException(401,'此专用链接已撤销或到期，请使用常规查询')
    elif not row.query_enabled or row.access_version!=grant.access_version:raise HTTPException(401,'信息查询已重置，请重新校验或联系管理员')
    return grant,row

@router.get('/lookup/public/capabilities')
async def capabilities(response: Response):
    private_response(response)
    return {'query_requires':['record_number','phone_last_four','one_use_captcha'],'grant_minutes':15,'confirmation_requires_explicit_acknowledgement':True}

@router.post('/lookup/public/access')
async def access_link(data: LinkRedeem,request: Request,response: Response,db: AsyncSession=Depends(get_db)):
    private_response(response)
    await rate(db,'link-ip',client_ip(request) or 'unknown',30)
    token_hash=hashlib.sha256(data.token.encode()).hexdigest()
    link=(await db.execute(select(OrderAccessLink).where(OrderAccessLink.token_hash==token_hash))).scalar_one_or_none()
    row=await service.get_order(db,link.order_id) if link else None
    if link:await db.refresh(link)
    if not row or not service.link_open(row) or link.revoked or link.policy_version!=row.link_version or (link.expires_at and utc(link.expires_at)<=now()):
        await log_query(db,request,token_hash,'link_denied',row.id if row else None);await db.commit()
        raise HTTPException(400,'此链接已关闭或失效，可通过编号、后四位和验证码常规查询')
    import secrets
    token=secrets.token_urlsafe(32);expiry=now()+timedelta(minutes=15)
    for cutoff in (service.link_cutoff(row),utc(link.expires_at) if link.expires_at else None):
        if cutoff:expiry=min(expiry,cutoff)
    # A link is reusable, while each browser receives a separate short-lived, device-bound grant.
    link.used_at=now();link.use_count+=1
    db.add(OrderGrant(token_hash=hashlib.sha256(token.encode()).hexdigest(),order_id=row.id,access_version=row.access_version,
        channel='link',link_version=row.link_version,link_id=link.id,client_hash=client_hash(request),expires_at=expiry))
    await log_query(db,request,row.number,'link_authorized',row.id);await db.commit()
    return {'token':token,'expires_at':expiry,'order':await service.public_order(db,row),'server_time':now(),'via_link':True}

@router.get('/lookup/public/challenge')
async def public_challenge(request: Request,response: Response,db: AsyncSession=Depends(get_db)):
    private_response(response);return await challenge(db,request)

@router.post('/lookup/public/query')
async def public_query(data: QueryInput,request: Request,response: Response,db: AsyncSession=Depends(get_db)):
    return await verify_order(data,request,response,db,'form')

@router.post('/lookup/public/verify-confirmation')
async def receipt_verify(data: ReceiptVerify,request: Request,response: Response,db: AsyncSession=Depends(get_db)):
    return await verify_order(data,request,response,db,'receipt')

@router.post('/lookup/public/receipt-scan')
async def receipt_scan(data: ReceiptScan,request: Request,response: Response,db: AsyncSession=Depends(get_db)):
    private_response(response)
    await rate(db,'receipt-scan-ip',client_ip(request) or 'unknown',30,60)
    await rate(db,'receipt-scan-card',hashlib.sha256(data.token.encode()).hexdigest(),60,60)
    return await receipt.scan(db,data.token,request,data.visit_id)

async def verify_order(data,request,response,db,channel):
    private_response(response)
    number=service.normalize_number(data.number)
    await rate(db,'lookup-ip',client_ip(request) or 'unknown',20)
    await rate(db,'lookup-order',number,6)
    valid=await consume_challenge(db,request,data.challenge_id,data.captcha)
    row=None
    if valid:row=(await db.execute(select(OrderRecord).where(OrderRecord.number==number))).scalar_one_or_none()
    expected=digest('phone-suffix',number+data.suffix)
    matched=hmac.compare_digest(row.suffix_hash if row else '0'*64,expected)
    if not valid or not row or not matched or not row.query_enabled:
        await log_query(db,request,number,'denied',row.id if row else None);await db.commit()
        raise HTTPException(400,'查询信息不匹配或已失效，请核对编号、后四位并刷新验证码重试')
    receipt_info={}
    if channel=='receipt':
        row=await service.get_order(db,row.id)
        if not row.query_enabled:raise HTTPException(400,'查询信息不匹配或已失效，请重新核对')
        receipt_info={**await receipt.state(db,row),**(await receipt.visit(db,row,request,data.visit_id) if data.visit_id else await receipt.history(db,row))}
        if receipt_info['state'] in ('received','completed','cancelled'):
            await db.commit()
            return {**receipt_info,'order_number':row.number,'stage':row.stage,'already_confirmed':receipt_info['state'] in ('received','completed'),'server_time':now()}
    import secrets
    token=secrets.token_urlsafe(32);expiry=now()+timedelta(minutes=5 if channel=='receipt' else 15)
    db.add(OrderGrant(token_hash=hashlib.sha256(token.encode()).hexdigest(),order_id=row.id,
        access_version=row.access_version,channel=channel,client_hash=client_hash(request),expires_at=expiry))
    await log_query(db,request,number,'receipt_verified' if channel=='receipt' else 'authorized',row.id);await db.commit()
    if channel=='receipt':return {**receipt_info,'token':token,'expires_at':expiry,'order_number':row.number,'stage':row.stage,'server_time':now()}
    return {'token':token,'expires_at':expiry,'order':await service.public_order(db,row),'server_time':now()}

@router.get('/lookup/public/view')
async def public_view(request: Request,response: Response,version: int=Query(0,ge=0),wait: int=Query(20,ge=0,le=20),
    x_order_token: str | None=Header(None,alias="X-Query-Token"),db: AsyncSession=Depends(get_db)):
    private_response(response)
    grant,row=await granted(db,request,x_order_token)
    if grant.channel=='receipt':raise HTTPException(403,'本次授权仅用于收货确认')
    await rate(db,'view',grant.token_hash,80,60)
    event=signals.event(row.id)
    await db.refresh(row)  # Subscribe before rereading revision, avoiding a lost change notification.
    expiry=utc(grant.expires_at)
    order_id=row.id
    if row.version==version and wait:
        await db.rollback()  # Release the PG connection before waiting; do not pin the pool.
        await signals.wait(event,min(wait,max(0,(expiry-now()).total_seconds())))
        grant,row=await granted(db,request,x_order_token)
    if row.version==version:return {'changed':False,'version':version,'server_time':now()}
    await log_query(db,request,row.number,'updated_view',order_id);await db.commit()
    return {'changed':True,'order':await service.public_order(db,row),'server_time':now()}

@router.get('/admin/orders/config')
async def admin_config(actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    storage=await db.get(OrderStorage,'attachments')
    return {'key_ready':bool(settings.ORDER_DATA_KEY),'online_payment_enabled':False,'public_base_url':settings.ORDER_PUBLIC_BASE_URL,
        'used_bytes':storage.used_bytes if storage else 0,'quota_bytes':max(1,settings.ORDER_ATTACHMENT_QUOTA_MB)*1024*1024,
        'stages':service.STAGES,'carriers':service.CARRIERS}

@router.get('/admin/order-query-logs')
async def all_query_logs(page: int=Query(1,ge=1),actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    total=(await db.execute(select(func.count()).select_from(OrderQueryLog))).scalar_one()
    rows=(await db.execute(select(OrderQueryLog,OrderRecord.number).outerjoin(OrderRecord,OrderRecord.id==OrderQueryLog.order_id)
        .order_by(OrderQueryLog.created_at.desc(),OrderQueryLog.id).offset((page-1)*20).limit(20))).all()
    return {'items':[{**query_entry(r),'order_number':number,'order_id':r.order_id} for r,number in rows],'total':total,'page':page}

@router.get('/admin/orders')
async def list_orders(page: int=Query(1,ge=1),page_size: int=Query(20,ge=1,le=50),q: str=Query('',max_length=120),
    stage: str=Query('',max_length=24),archived: bool=False,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    data_key();archived_ids=select(OrderArchive.order_id).where(OrderArchive.archived.is_(True));query=select(OrderRecord).where(OrderRecord.id.in_(archived_ids) if archived else OrderRecord.id.not_in(archived_ids))
    if q.strip():query=query.where(OrderRecord.number.icontains(q.strip(),autoescape=True)|OrderRecord.title.icontains(q.strip(),autoescape=True))
    if stage:query=query.where(OrderRecord.stage==stage)
    total=(await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows=(await db.execute(query.order_by(OrderRecord.updated_at.desc(),OrderRecord.id).offset((page-1)*page_size).limit(page_size))).scalars().all()
    counts=dict((await db.execute(select(OrderRecord.stage,func.count()).where(OrderRecord.id.not_in(archived_ids)).group_by(OrderRecord.stage))).all())
    return {'items':[{'id':r.id,'number':r.number,'title':r.title,'kind':r.kind,'stage':r.stage,'total_cents':r.total_cents,
        'customer_label':unseal(r.private_cipher,'order:'+r.id)['customer_label'],'version':r.version,'query_enabled':r.query_enabled,
        'updated_at':utc(r.updated_at),**(await service.payment_totals(db,r.id))} for r in rows],
        'total':total,'page':page,'page_size':page_size,'counts':counts,'archived_total':(await db.execute(select(func.count()).select_from(OrderArchive).where(OrderArchive.archived.is_(True)))).scalar_one()}

@router.post('/admin/orders',status_code=201)
async def create_order(data: OrderCreate,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    body=data.model_dump(mode='json');fp=fingerprint(body)
    repeated=(await db.execute(select(OrderRecord).where(OrderRecord.creation_key==str(data.request_key)))).scalar_one_or_none()
    if repeated:
        if repeated.creation_fingerprint!=fp:raise HTTPException(409,'该新建请求已用于其他内容')
        return await service.admin_order(db,repeated)
    from sqlalchemy.exc import IntegrityError
    private={k:body[k] for k in ('customer_label','phone','private_note','delivery_mode')}
    for attempt in range(5):
        number=service.new_number();order_id=ident()
        row=OrderRecord(id=order_id,number=number,creation_key=str(data.request_key),creation_fingerprint=fp,title=data.title,kind=data.kind,
            total_cents=int(data.total*100),private_cipher=seal(private,'order:'+order_id),suffix_hash=digest('phone-suffix',number+data.phone[-4:]))
        try:
            async with db.begin_nested():
                db.add(row);await db.flush()
            break
        except IntegrityError:
            repeated=(await db.execute(select(OrderRecord).where(OrderRecord.creation_key==str(data.request_key)))).scalar_one_or_none()
            if repeated:
                if repeated.creation_fingerprint!=fp:raise HTTPException(409,'该新建请求已用于其他内容')
                return await service.admin_order(db,repeated)
    else:raise HTTPException(503,'生成编号暂时繁忙，请使用相同请求重试')
    await service.append_event(db,row,actor,request,data.request_key,body,'created',{'title':'订单已确认','text':data.customer_summary or '订单已登记，后续进展会更新在这里。','stage':'confirmed'},True)
    await db.commit();signals.notify(row.id)
    return await service.admin_order(db,row)

@router.get('/admin/orders/{order_id}')
async def order_detail(order_id: str,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    return await service.admin_order(db,await service.get_order(db,order_id))

@router.put('/admin/orders/{order_id}')
async def edit_order(order_id: str,data: OrderEdit,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    await service.require_writable(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试；当前输入保留')
    selected_mode=('service' if data.kind=='service' else 'shipping') if data.delivery_mode=='auto' else data.delivery_mode
    if row.stage in ('shipped','received') and selected_mode!='shipping':raise HTTPException(422,'已进入物流阶段，不能改为无物流交付，请先核对订单记录')
    if row.stage=='delivered' and selected_mode=='shipping':raise HTTPException(422,'已登记非物流交付，请先核对订单记录再调整方式')
    totals=await service.payment_totals(db,row.id)
    if int(data.total*100)<totals['net_cents']:raise HTTPException(422,'订单金额不能小于当前登记净收款，请先核对退款或更正记录')
    private={k:body[k] for k in ('customer_label','phone','private_note','delivery_mode')}
    old=unseal(row.private_cipher,'order:'+row.id)
    access_changed=data.phone!=old['phone'] or data.query_enabled!=row.query_enabled
    changes={'title':data.title,'kind':data.kind,'total_cents':int(data.total*100),'private_cipher':seal(private,'order:'+row.id),
        'suffix_hash':digest('phone-suffix',row.number+data.phone[-4:]),'query_enabled':data.query_enabled,
        'access_version':row.access_version+int(access_changed)}
    await service.append_event(db,row,actor,request,data.request_key,body,'edited',{'title':'订单资料已调整','text':'基础资料或查询权限更新。','access_reset':access_changed},changes=changes)
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/events')
async def add_event(order_id: str,data: EventAdd,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    await service.require_writable(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试；当前输入保留')
    await service.valid_attachments(db,row.id,data.attachment_ids,'progress')
    visible=data.customer_visible if data.kind=='progress' else data.kind!='note'
    payload={'title':data.title,'text':data.text,'attachment_ids':[str(x) for x in data.attachment_ids]};changes={}
    if data.kind=='correction':
        original=await db.get(OrderEvent,str(data.corrects_id)) if data.corrects_id else None
        if not original or original.order_id!=row.id:raise HTTPException(422,'请选择本单需要补充更正的历史事件')
        visible=original.customer_visible;payload['corrects_id']=original.id
    if data.stage:
        if data.kind not in ('progress','status','shipment','correction'):raise HTTPException(422,'此记录类型不能调整阶段')
        if data.kind=='progress' and not visible:raise HTTPException(422,'同步阶段的进度请设为客户可见，或只追加内部说明')
        if data.stage in ('shipped','received') and service.delivery_mode(row)!='shipping':raise HTTPException(422,'此交付方式不使用物流阶段')
        payload.update(previous_stage=row.stage,stage=data.stage);changes['stage']=data.stage
    if data.kind=='shipment':
        if service.delivery_mode(row)!='shipping':raise HTTPException(422,'此订单不采用快递发货，请登记交付')
        if not data.carrier or not data.tracking_number or not re.fullmatch(r'[A-Za-z0-9-]{6,40}',data.tracking_number):raise HTTPException(422,'请填写承运方与有效运单号')
        payload.update(carrier=data.carrier,carrier_label=service.CARRIERS[data.carrier],tracking_number=data.tracking_number,tracking_url=service.tracking_url(data.tracking_number),stage='shipped',previous_stage=row.stage);changes['stage']='shipped'
    if data.kind=='status' and not data.stage:raise HTTPException(422,'请选择新的订单阶段')
    target_stage=changes.get('stage',row.stage)
    if target_stage in ('completed','cancelled') and row.closed_at is None:changes['closed_at']=now()
    elif target_stage not in ('completed','cancelled') and row.closed_at is not None:
        changes.update(closed_at=None,link_version=row.link_version+1)
    await service.append_event(db,row,actor,request,data.request_key,body,data.kind,payload,visible,data.occurred_at,changes)
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/payments')
async def add_payment(order_id: str,data: PaymentAdd,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    await service.require_writable(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试；当前输入保留')
    await service.valid_attachments(db,row.id,data.attachment_ids,'payment')
    totals=await service.payment_totals(db,row.id);amount=int(data.amount*100)
    if data.direction=='refund' and amount>totals['net_cents']:raise HTTPException(422,'退款金额超过当前登记净收款')
    if data.direction=='received' and amount+totals['net_cents']>row.total_cents:raise HTTPException(422,'收款超过订单应收，请核对金额或先调整订单总额')
    payment_id=ident();occurred=data.occurred_at or now()
    event=await service.append_event(db,row,actor,request,data.request_key,body,'payment',{'title':'手工登记收退款','text':data.note,'payment_id':payment_id,'direction':data.direction,'amount_cents':amount},occurred_at=occurred)
    db.add(OrderPayment(id=payment_id,order_id=row.id,event_id=event.id,direction=data.direction,amount_cents=amount,
        details_cipher=seal({'channel':data.channel,'reference':data.reference,'note':data.note,'attachment_ids':[str(x) for x in data.attachment_ids]},'payment:'+payment_id),occurred_at=occurred))
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/payments/{payment_id}/void')
async def void_payment(order_id: str,payment_id: str,data: VoidPayment,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body={**data.model_dump(mode='json'),'payment_id':payment_id}
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    await service.require_writable(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试')
    payment=await db.get(OrderPayment,payment_id)
    if not payment or payment.order_id!=row.id:raise HTTPException(404,'记录不存在')
    if payment.voided_at:raise HTTPException(409,'该记录已经冲销')
    totals=await service.payment_totals(db,row.id)
    if payment.direction=='received' and totals['net_cents']<payment.amount_cents:raise HTTPException(422,'冲销后净收款为负，请先核对关联退款')
    event=await service.append_event(db,row,actor,request,data.request_key,body,'payment_void',{'title':'冲销手工登记','text':data.reason,'payment_id':payment_id,'amount_cents':payment.amount_cents,'direction':payment.direction})
    payment.voided_at=event.recorded_at
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/attachments')
async def upload_image(order_id: str,request: Request,file: UploadFile=File(...),version: int=Form(...),request_key: str=Form(...),
    purpose: str=Form('payment'),label: str=Form('凭证图片'),actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    from uuid import UUID
    try:UUID(request_key)
    except ValueError:raise HTTPException(422,'请求标识无效')
    if purpose not in ('payment','progress') or not 1<=len(label.strip())<=80:raise HTTPException(422,'图片用途或名称无效')
    await rate(db,'image-upload',actor.uid,30)
    raw=await file.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise HTTPException(413,'原图请小于 2 MB')
    checksum=hashlib.sha256(raw).hexdigest();body={'version':version,'purpose':purpose,'label':label,'sha256':checksum}
    row=await service.get_order(db,order_id)
    previous=await service.repeated(db,order_id,request_key,body)
    if previous:return {**await service.admin_order(db,row),'uploaded_attachment_id':unseal(previous.payload_cipher,'event:'+previous.id)['attachment_id']}
    await service.require_writable(db,row)
    if row.version!=version:raise HTTPException(409,'订单已更新，请刷新后重新上传')
    count=(await db.execute(select(func.count()).select_from(OrderAttachment).where(OrderAttachment.order_id==order_id))).scalar_one()
    if count>=12:raise HTTPException(422,'每单最多保留 12 张图片')
    preview,mime=await asyncio.to_thread(service.normalized_image,raw)
    attachment_id=ident();original=encrypt(raw,'original:'+attachment_id);small=encrypt(preview,'preview:'+attachment_id);size=len(original)+len(small)
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    await db.execute(insert(OrderStorage).values(key='attachments',used_bytes=0).on_conflict_do_nothing(index_elements=[OrderStorage.key]))
    result=await db.execute(update(OrderStorage).where(OrderStorage.key=='attachments',OrderStorage.used_bytes+size<=max(1,settings.ORDER_ATTACHMENT_QUOTA_MB)*1024*1024).values(used_bytes=OrderStorage.used_bytes+size))
    if result.rowcount!=1:raise HTTPException(413,'订单凭证存储配额已满，请联系运营者扩容后再上传')
    db.add(OrderAttachment(id=attachment_id,order_id=row.id,purpose=purpose,label=label.strip(),original_cipher=original,preview_cipher=small,
        original_type=mime,original_sha256=checksum,original_bytes=len(raw),stored_bytes=size))
    await service.append_event(db,row,actor,request,request_key,body,'attachment',{'title':'上传私有图片','text':label.strip(),'attachment_id':attachment_id,'sha256':checksum,'purpose':purpose})
    await db.commit();signals.notify(row.id);return {**await service.admin_order(db,row),'uploaded_attachment_id':attachment_id}

@router.get('/admin/orders/{order_id}/images/{attachment_id}')
async def admin_image(order_id: str,attachment_id: str,request: Request,original: bool=False,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    file=await db.get(OrderAttachment,attachment_id)
    if not file or file.order_id!=order_id:raise HTTPException(404,'图片不存在')
    from ..services.audit import record_audit
    await record_audit(db,actor=actor,action='order.evidence_read',resource='orders/'+order_id,detail=f'{attachment_id}; original={original}',ip=client_ip(request));await db.commit()
    content=decrypt(file.original_cipher if original else file.preview_cipher,('original:' if original else 'preview:')+file.id)
    return Response(content,media_type=file.original_type if original else 'image/webp',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Content-Disposition':f'attachment; filename="evidence-{file.id}"' if original else 'inline'})

@router.get('/lookup/public/images/{attachment_id}')
async def public_image(attachment_id: str,request: Request,x_order_token: str | None=Header(None,alias="X-Query-Token"),db: AsyncSession=Depends(get_db)):
    grant,row=await granted(db,request,x_order_token)
    if grant.channel=='receipt':raise HTTPException(403,'确认授权不能读取记录图片')
    await rate(db,'image-view',grant.token_hash,30,60)
    file=await db.get(OrderAttachment,attachment_id)
    if not file or file.order_id!=row.id or file.purpose!='progress':raise HTTPException(404,'图片不可用')
    events=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==row.id,OrderEvent.customer_visible.is_(True)))).scalars().all()
    if not any(attachment_id in unseal(e.payload_cipher,'event:'+e.id).get('attachment_ids',[]) for e in events):raise HTTPException(404,'图片不可用')
    await log_query(db,request,row.number,'image_view',row.id);await db.commit()
    return Response(decrypt(file.preview_cipher,'preview:'+file.id),media_type='image/webp',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

@router.get('/admin/orders/{order_id}/queries')
async def query_logs(order_id: str,page: int=Query(1,ge=1),actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    await service.get_order(db,order_id)
    query=select(OrderQueryLog).where(OrderQueryLog.order_id==order_id)
    total=(await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows=(await db.execute(query.order_by(OrderQueryLog.created_at.desc(),OrderQueryLog.id).offset((page-1)*20).limit(20))).scalars().all()
    return {'items':[query_entry(r) for r in rows],'total':total,'page':page}

@router.get('/admin/orders/{order_id}/audit-export')
async def export_audit(order_id: str,request: Request,response: Response,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);valid=await service.integrity(db,row)
    from ..services.audit import record_audit
    await record_audit(db,actor=actor,action='order.audit_export',resource='orders/'+row.id,detail=f'integrity={valid}',ip=client_ip(request));await db.commit()
    private_response(response)
    return {'integrity_valid':valid,'exported_at':now(),'notice':'应用级 HMAC 事件链，可检查数据库记录完整性；并非独立不可篡改存证。','order':await service.admin_order(db,row)}

@router.get('/admin/orders/{order_id}/export')
async def export_order(order_id: str,request: Request,format: str=Query('pdf',pattern='^(pdf|csv|json)$'),
    scope: str=Query('customer',pattern='^(customer|internal)$'),images: bool=True,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    from ..services import order_export
    from ..services.settings import get_setting
    from ..services.audit import record_audit
    if export_slot.locked():raise HTTPException(429,'另一份记录正在导出，请稍后重试',headers={'Retry-After':'5'})
    async with export_slot:
        await rate(db,'order-export',actor.uid,15,60)
        row=await service.get_order(db,order_id)
        snapshot={'site_name':await get_setting(db,'site.site_name','Harness'),'scope':scope,'exported_at':now(),
            'integrity_valid':await service.integrity(db,row),'order':await (service.admin_order(db,row) if scope=='internal' else service.public_order(db,row))}
        if len(snapshot['order']['events'])>2000:raise HTTPException(422,'记录过多，请联系运营者分段归档后导出')
        pictures={}
        if format=='pdf' and images:
            ids={str(file_id) for event in snapshot['order']['events'] for file_id in event['payload'].get('attachment_ids',[])}
            if scope=='internal':ids.update(str(file_id) for payment in snapshot['order']['payments'] for file_id in payment.get('attachment_ids',[]))
            if ids:
                files=(await db.execute(select(OrderAttachment).where(OrderAttachment.order_id==order_id,OrderAttachment.id.in_(ids)))).scalars().all()
                for file in files:
                    if scope=='internal' or file.purpose=='progress':pictures[file.id]=(decrypt(file.preview_cipher,'preview:'+file.id),file.label)
        await record_audit(db,actor=actor,action='order.export_requested',resource='orders/'+row.id,
            detail=f'format={format}; scope={scope}; images={images}; integrity={snapshot["integrity_valid"]}',ip=client_ip(request))
        await db.commit()  # Do not pin a PG connection while generating the document.
        number=row.number
        try:
            content=await asyncio.to_thread(order_export.pdf_export,snapshot,pictures) if format=='pdf' else (order_export.csv_export(snapshot) if format=='csv' else order_export.json_export(snapshot))
        except Exception:
            import logging
            logging.getLogger('harness.orders').exception('Order export generation failed')
            raise HTTPException(503,'记录导出暂时失败，请稍后重试或改用其他格式')
        await record_audit(db,actor=actor,action='order.export',resource='orders/'+order_id,detail=f'format={format}; scope={scope}; bytes={len(content)}',ip=client_ip(request));await db.commit()
        return Response(content,media_type={'pdf':'application/pdf','csv':'text/csv; charset=utf-8','json':'application/json'}[format],
            headers={'Content-Disposition':f'attachment; filename="Harness-order-{number}-{scope}.{format}"','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})

def link_metadata(link,row):
    cutoff=service.link_cutoff(row)
    expires=min(filter(None,(cutoff,utc(link.expires_at) if link.expires_at else None)),default=None)
    status='available'
    if link.revoked:status='revoked'
    elif link.policy_version!=row.link_version:status='replaced'
    elif expires and expires<=now():status='expired'
    elif not row.link_enabled:status='disabled'
    return {'id':link.id,'label':link.label,'created_at':utc(link.created_at),'expires_at':expires,
        'last_used_at':utc(link.used_at) if link.used_at else None,'use_count':link.use_count,'status':status}

@router.get('/admin/orders/{order_id}/access-links')
async def list_links(order_id: str,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id)
    links=(await db.execute(select(OrderAccessLink).where(OrderAccessLink.order_id==order_id)
        .order_by(OrderAccessLink.created_at.desc(),OrderAccessLink.id).limit(100))).scalars().all()
    return {'items':[link_metadata(link,row) for link in links]}

@router.post('/admin/orders/{order_id}/link-policy')
async def set_link_policy(order_id: str,data: LinkPolicy,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试')
    changes={'link_enabled':data.enabled,'link_grace_hours':data.grace_hours,'link_version':row.link_version+1}
    await service.append_event(db,row,actor,request,data.request_key,body,'link_policy',
        {'title':'专用链接策略调整','enabled':data.enabled,'grace_hours':data.grace_hours,'text':'此前生成的链接及链接查询授权均已失效，常规查询不受影响。'},changes=changes)
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/access-links',status_code=201)
async def issue_link(order_id: str,data: LinkIssue,request: Request,response: Response,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    private_response(response)
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):raise HTTPException(409,'此请求的链接已生成，令牌仅显示一次。请刷新后撤销旧链接或生成另一条')
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试')
    if not service.link_open(row):raise HTTPException(422,'请先开启专用链接通道；订单结束后的有效期也需尚未届满')
    active=(await db.execute(select(func.count()).select_from(OrderAccessLink).where(OrderAccessLink.order_id==order_id,
        OrderAccessLink.revoked.is_(False),OrderAccessLink.policy_version==row.link_version,
        (OrderAccessLink.expires_at.is_(None))|(OrderAccessLink.expires_at>now())))).scalar_one()
    if active>=20:raise HTTPException(422,'每单最多保留 20 条有效链接，请先撤销不再使用的链接')
    import secrets
    token='ot_'+secrets.token_urlsafe(32)
    link=OrderAccessLink(id=ident(),order_id=row.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),policy_version=row.link_version,label=data.label,expires_at=data.expires_at)
    db.add(link)
    await service.append_event(db,row,actor,request,data.request_key,body,'link_issue',
        {'title':'生成专用查询链接','link_id':link.id,'label':data.label,'expires_at':body['expires_at'],'text':'有效期内可重复使用；令牌不写入审计内容。'})
    await db.commit();signals.notify(row.id)
    return {'order':await service.admin_order(db,row),'link':link_metadata(link,row),'token':token}

@router.post('/admin/orders/{order_id}/access-links/{link_id}/revoke')
async def revoke_link(order_id: str,link_id: str,data: Mutation,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body={**data.model_dump(mode='json'),'link_id':link_id}
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试')
    link=await db.get(OrderAccessLink,link_id)
    if not link or link.order_id!=order_id:raise HTTPException(404,'链接不存在')
    link.revoked=True
    await service.append_event(db,row,actor,request,data.request_key,body,'link_revoke',{'title':'撤销专用查询链接','link_id':link_id,'text':'该链接及其当前查询授权失效，常规查询不受影响。'})
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/admin/orders/{order_id}/archive')
async def archive_order(order_id: str,data: ArchiveChange,request: Request,actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    row=await service.get_order(db,order_id);body=data.model_dump(mode='json')
    if await service.repeated(db,order_id,data.request_key,body):return await service.admin_order(db,row)
    if row.version!=data.version:raise HTTPException(409,'订单已更新，请刷新后重试')
    if data.archived and row.stage not in ('completed','cancelled'):raise HTTPException(422,'请先完成或取消订单，再归档')
    archive=await db.get(OrderArchive,row.id)
    if not archive:archive=OrderArchive(order_id=row.id);db.add(archive)
    archive.archived=data.archived;archive.archived_at=now() if data.archived else None;archive.reason=data.reason
    event=await service.append_event(db,row,actor,request,data.request_key,body,'archive' if data.archived else 'restore',
        {'title':'归档订单' if data.archived else '恢复归档订单','text':data.reason or ('已整理归档，查询规则保持不变。' if data.archived else '恢复到订单工作台。')})
    archive.archived_at=event.recorded_at if data.archived else None
    await db.commit();signals.notify(row.id);return await service.admin_order(db,row)

@router.post('/lookup/public/confirm')
async def confirm_receipt(data: ReceiptConfirmation,request: Request,response: Response,x_order_token: str|None=Header(None,alias="X-Query-Token"),db: AsyncSession=Depends(get_db)):
    from types import SimpleNamespace
    private_response(response)
    grant,row=await granted(db,request,x_order_token)
    if grant.channel!='receipt':raise HTTPException(403,'提交确认前请重新核对手机号后四位与验证码')
    await rate(db,'receipt',client_ip(request) or 'unknown',10)
    row=await service.get_order(db,row.id);body={'request_key':str(data.request_key),'acknowledged':True,'action':'customer-receipt'}
    if not row.query_enabled or row.access_version!=grant.access_version:raise HTTPException(401,'查询已变更，请重新核对')
    if row.stage=='cancelled':raise HTTPException(409,'该订单已取消，不能重复提交收货确认')
    repeated=await service.repeated(db,row.id,data.request_key,body)
    if repeated:return {'confirmed':True,'order_number':row.number,'stage':row.stage,'confirmed_at':utc(repeated.recorded_at)}
    receipts=(await db.execute(select(OrderEvent).where(OrderEvent.order_id==row.id,OrderEvent.kind=='receipt').order_by(OrderEvent.seq.desc()).limit(1))).scalar_one_or_none()
    if row.stage in ('received','completed') or receipts:
        return {'confirmed':True,'order_number':row.number,'stage':row.stage,'state':'completed' if row.stage=='completed' else 'received','confirmed_at':utc(receipts.recorded_at) if receipts else None,'already_confirmed':True}
    await service.require_writable(db,row)
    if service.delivery_mode(row)!='shipping' or row.stage not in ('shipped','received'):raise HTTPException(422,'当前记录尚未进入可确认收货的阶段，请联系管理人员核对')
    actor=SimpleNamespace(uid='customer-receipt',username='客户确认收货')
    event=await service.append_event(db,row,actor,request,data.request_key,body,'receipt',
        {'title':'收货已确认','text':'本人经手机号后四位和图形验证码核对后，主动确认已实际收到并核对对应物品。','stage':'received','previous_stage':row.stage},True,changes={'stage':'received'})
    await log_query(db,request,row.number,'receipt_confirmed',row.id);await db.commit();signals.notify(row.id)
    return {'confirmed':True,'order_number':row.number,'stage':row.stage,'state':'received','confirmed_at':utc(event.recorded_at)}

@router.get('/admin/orders/{order_id}/receipt-card')
async def receipt_card(order_id: str,request: Request,format: str=Query('svg',pattern='^(svg|pdf)$'),actor=Depends(owner),db: AsyncSession=Depends(get_db)):
    from ..services.order_export import receipt_card_export
    from ..services.settings import get_setting
    from ..services.audit import record_audit
    from urllib.parse import urlsplit,urlunsplit,urlencode
    row=await service.get_order(db,order_id)
    if service.delivery_mode(row)!='shipping':raise HTTPException(422,'非快递订单不使用包裹收货二维码')
    base=urlsplit(settings.ORDER_PUBLIC_BASE_URL or 'https://platformharness.ltd/lookup')
    if base.scheme!='https' or not base.hostname or base.username or base.password:raise HTTPException(503,'请先配置可公开访问的 HTTPS 订单查询地址')
    link=urlunsplit((base.scheme,base.netloc,'/lookup/confirm','',urlencode({'ref':row.number,'qr':receipt.qr_token(row)})))
    site_name=await get_setting(db,'site.site_name','Harness')
    await record_audit(db,actor=actor,action='order.receipt_card',resource='orders/'+row.id,detail=f'format={format}; verification required',ip=client_ip(request));await db.commit()
    if export_slot.locked():raise HTTPException(429,'文档正在生成，请稍后重试')
    async with export_slot:content=await asyncio.to_thread(receipt_card_export,row.number,link,site_name,format)
    return Response(content,media_type='image/svg+xml' if format=='svg' else 'application/pdf',headers={
        'Content-Disposition':f'attachment; filename="Harness-confirmation-{row.number}.{format}"','Cache-Control':'private, no-store',
        'X-Content-Type-Options':'nosniff','X-Receipt-URL':link,'Referrer-Policy':'no-referrer'})
