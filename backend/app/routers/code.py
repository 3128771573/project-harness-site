"""Public code distribution. No login, execution, arbitrary URL fetch or uploads."""
import io, json, base64
from urllib.parse import urlencode, quote
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..code_models import CodeEntry, CodeRevision, CodeShare, CodeCategory, CodeMirror
from ..code_schemas import Event
from ..services.code_library import ORIGIN, entry, revision, share_for, metric, limit, project_zip
from ..config import settings

router=APIRouter(prefix='/code',tags=['code'])

@router.get('/catalog')
async def catalog(db:AsyncSession=Depends(get_db)):
    entries=(await db.execute(select(CodeEntry).where(CodeEntry.state=='published').order_by(CodeEntry.updated_at.desc()))).scalars().all()
    items=[{**x.public_meta,'id':x.id,'slug':x.slug,'category':x.category,'latest':x.latest,'updated_at':x.updated_at.isoformat()} for x in entries]
    return {'items':items,'categories':sorted(set(x.category for x in entries if x.category))}

@router.get('/go/{share_id}')
async def go(share_id:str,request:Request,db:AsyncSession=Depends(get_db)):
    limit(request,'go',120)
    s=await db.get(CodeShare,share_id)
    if not s or not s.enabled:return HTMLResponse('<meta charset="utf-8"><h1>分享入口已停用</h1><a href="/code">浏览公开代码</a>',status_code=410,headers={'Cache-Control':'no-store'})
    obj=await entry(db,s.entry_id,True);rev=await revision(db,obj,s.revision)
    target=ORIGIN+'/code/'+obj.slug
    if s.destination=='mirror':
        m=(await db.execute(select(CodeMirror).where(CodeMirror.entry_id==obj.id,CodeMirror.revision==rev.number,CodeMirror.confirmed.is_(True)).order_by(CodeMirror.updated_at.desc()).limit(1))).scalar_one_or_none()
        if m:target=m.url
    await metric(db,obj,rev.number,'redirect',s.id);await db.commit()
    return RedirectResponse(target+'?'+urlencode({'v':rev.number,'share':s.id,'view':s.view}),status_code=302,headers={'Cache-Control':'no-store'})

@router.get('/entries/{slug}')
async def detail(slug:str,v:int=Query(0,ge=0),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,slug,True);rev=await revision(db,obj,v)
    versions=(await db.execute(select(CodeRevision.number,CodeRevision.created_at).where(CodeRevision.entry_id==obj.id).order_by(CodeRevision.number.desc()))).all()
    data={**rev.data,'images':[{'id':im['id'],'alt':im.get('alt',''),'url':f'/api/v1/code/entries/{obj.slug}/images/{im["id"]}?v={rev.number}'} for im in rev.data.get('images',[])]}
    return {**data,'id':obj.id,'slug':obj.slug,'category':obj.category,'version':rev.number,'latest':obj.latest,'published_at':rev.created_at.isoformat(),'versions':[{'number':n,'date':d.isoformat()} for n,d in versions]}

@router.get('/entries/{slug}/images/{image_id}')
async def demo_image(slug:str,image_id:str,v:int=Query(0,ge=0),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,slug,True);rev=await revision(db,obj,v)
    image=next((im for im in rev.data.get('images',[]) if im['id']==image_id),None)
    if not image:raise HTTPException(404,'演示图片不存在')
    return Response(base64.b64decode(image['data']),media_type='image/webp',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

@router.post('/entries/{slug}/events',status_code=204)
async def events(slug:str,payload:Event,request:Request,db:AsyncSession=Depends(get_db)):
    limit(request,'events',90)
    obj=await entry(db,slug,True);rev=await revision(db,obj,payload.revision)
    if not settings.log_retention['page_enabled']:return Response(status_code=204)
    s=await share_for(db,payload.share,obj,rev.number)
    await metric(db,obj,rev.number,payload.kind,s.id if s else '',payload.event_id);await db.commit()
    return Response(status_code=204)

@router.get('/entries/{slug}/download')
async def download(slug:str,request:Request,v:int=Query(0,ge=0),file:str='',share:str='',db:AsyncSession=Depends(get_db)):
    limit(request,'download',30)
    obj=await entry(db,slug,True);rev=await revision(db,obj,v)
    s=await share_for(db,share,obj,rev.number)
    if file:
        f=next((f for f in rev.data['files'] if f['path']==file),None)
        if not f:raise HTTPException(404,'文件不存在')
        body=f['content'].encode();name=f['path'].rsplit('/',1)[-1];mime='text/plain; charset=utf-8'
    else:body=project_zip(rev.data);name=obj.slug+'-v'+str(rev.number)+'.zip';mime='application/zip'
    await metric(db,obj,rev.number,'download',s.id if s else '');await db.commit()
    return Response(body,media_type=mime,headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name,safe=''),'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})

# Mirrors send bounded, noncredentialed events only. Do not broaden global CORS.
@router.options('/mirror-events/{slug}')
async def mirror_options(slug:str,request:Request,db:AsyncSession=Depends(get_db)):
    origin=await allowed_mirror(db,slug,request)
    return Response(status_code=204,headers={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST','Access-Control-Allow-Headers':'Content-Type','Vary':'Origin'})

@router.get('/mirror-status/{slug}')
async def mirror_status(slug:str,request:Request,v:int=Query(0,ge=1),db:AsyncSession=Depends(get_db)):
    from urllib.parse import urlsplit
    obj=await entry(db,slug)
    origin=request.headers.get('origin','')
    mirrors=(await db.execute(select(CodeMirror).where(CodeMirror.entry_id==obj.id,CodeMirror.revision==v))).scalars().all()
    matching=[m for m in mirrors if urlsplit(m.url).scheme+'://'+urlsplit(m.url).netloc==origin]
    if not origin or not matching:raise HTTPException(403,'未登记的镜像来源')
    enabled=obj.state=='published' and any(m.confirmed for m in matching)
    from fastapi.responses import JSONResponse
    return JSONResponse({'enabled':enabled,'version':v},headers={'Access-Control-Allow-Origin':origin,'Vary':'Origin','Cache-Control':'no-store'})

async def allowed_mirror(db,slug,request):
    from urllib.parse import urlsplit
    obj=await entry(db,slug,True)
    origin=request.headers.get('origin','')
    rows=(await db.execute(select(CodeMirror.url).where(CodeMirror.entry_id==obj.id,CodeMirror.confirmed.is_(True)))).scalars().all()
    if not origin or origin not in {urlsplit(x).scheme+'://'+urlsplit(x).netloc for x in rows}:raise HTTPException(403,'未登记的镜像来源')
    return origin

@router.post('/mirror-events/{slug}',status_code=204)
async def mirror_events(slug:str,request:Request,db:AsyncSession=Depends(get_db)):
    origin=await allowed_mirror(db,slug,request)
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>2048:raise HTTPException(413,'事件过大')
    try:payload=Event.model_validate_json(raw)
    except ValueError:raise HTTPException(400,'事件格式不正确')
    await events(slug,payload,request,db)
    return Response(status_code=204,headers={'Access-Control-Allow-Origin':origin,'Vary':'Origin'})
