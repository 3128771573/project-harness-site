import asyncio, copy, io, json, re, urllib.request, zipfile
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from ...database import get_db
from ...deps import require_roles
from ...security import ROLE_SUPER_ADMIN
from ...models import User
from ...code_models import CodeEntry, CodeRevision, CodeCategory, CodeShare, CodeMirror, CodeMetric
from ...code_schemas import Save, Content, ShareInput, category_path, MAX_BYTES
from ...services.code_library import ORIGIN, META, KINDS, entry, revision, unpack_zip, project_zip, mirror_url, csv_bytes
from ...services.audit import record_audit
from ...services.client import client_ip

router=APIRouter(prefix='/code')
owner=require_roles(ROLE_SUPER_ADMIN)

async def commit(db):
    try:await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409,'网址或分类与其他修改冲突，请保留草稿并重新加载')

class Lock(BaseModel):
    model_config=ConfigDict(extra='forbid')
    lock:int=Field(ge=1)

async def locked(db,ident,lock):
    got=await db.execute(update(CodeEntry).where(CodeEntry.id==ident,CodeEntry.lock==lock).values(lock=CodeEntry.lock+1).returning(CodeEntry.id))
    if got.scalar_one_or_none() is None:raise HTTPException(409,'内容已被其他窗口修改，请保留草稿并重新加载')
    obj=await db.get(CodeEntry,ident,populate_existing=True)
    return obj

async def audit(db,actor,request,action,obj=None):
    await record_audit(db,actor=actor,action='code.'+action,resource=obj.id if obj else 'code-library',detail=None,ip=client_ip(request))

async def ensure_category(db,path):
    if not path:return
    for i in range(1,len(path.split('/'))+1):
        part='/'.join(path.split('/')[:i])
        if not (await db.execute(select(CodeCategory.id).where(CodeCategory.path==part))).scalar_one_or_none():db.add(CodeCategory(path=part));await db.flush()

def out(obj,full=False):
    result={'id':obj.id,'slug':obj.slug,'state':obj.state,'category':obj.category,'latest':obj.latest,'lock':obj.lock,'updated_at':obj.updated_at.isoformat(),'title':obj.draft.get('title',''),'language':obj.draft.get('language',''),'pinned':obj.draft.get('pinned',False)}
    result.update(languages=obj.draft.get('languages') or [obj.draft.get('language','')],platforms=obj.draft.get('platforms',[]),target=obj.draft.get('target',''))
    if full:result['content']=obj.draft
    return result

@router.get('/entries')
async def listing(actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    rows=(await db.execute(select(CodeEntry).order_by(CodeEntry.updated_at.desc()))).scalars().all()
    return {'items':[out(x) for x in rows],'categories':(await db.execute(select(CodeCategory.path).order_by(CodeCategory.path))).scalars().all()}

@router.post('/entries',status_code=201)
async def create(payload:Save,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    if payload.slug in ('new','admin','catalog','share','s'):raise HTTPException(400,'请更换链接名称')
    if (await db.execute(select(CodeEntry.id).where(CodeEntry.slug==payload.slug))).scalar_one_or_none():raise HTTPException(409,'链接名称已占用')
    await ensure_category(db,payload.category)
    obj=CodeEntry(slug=payload.slug,category=payload.category,draft=payload.content.model_dump());db.add(obj)
    await db.flush();await audit(db,actor,request,'create',obj);await commit(db);await db.refresh(obj)
    return out(obj,True)

@router.get('/entries/{ident}')
async def get(ident:str,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,ident);result=out(obj,True)
    versions=(await db.execute(select(CodeRevision).where(CodeRevision.entry_id==obj.id).order_by(CodeRevision.number.desc()))).scalars().all()
    result['versions']=[{'number':x.number,'note':x.data.get('release_note',''),'date':x.created_at.isoformat()} for x in versions]
    shares=(await db.execute(select(CodeShare).where(CodeShare.entry_id==obj.id).order_by(CodeShare.created_at.desc()))).scalars().all()
    result['shares']=[{'id':x.id,'label':x.label,'revision':x.revision,'view':x.view,'destination':x.destination,'enabled':x.enabled,'short_url':x.short_url,'url':ORIGIN+'/api/v1/code/go/'+x.id} for x in shares]
    mirrors=(await db.execute(select(CodeMirror).where(CodeMirror.entry_id==obj.id))).scalars().all()
    result['mirrors']=[{'id':m.id,'revision':m.revision,'url':m.url,'confirmed':m.confirmed} for m in mirrors]
    return result

@router.put('/entries/{ident}')
async def save(ident:str,payload:Save,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    obj=await locked(db,ident,payload.lock)
    if obj.latest and payload.slug!=obj.slug:raise HTTPException(400,'发布后的网址保持不变，可调整分类和标题')
    if obj.state=='archived':raise HTTPException(400,'请先恢复为草稿')
    if obj.slug!=payload.slug and (await db.execute(select(CodeEntry.id).where(CodeEntry.slug==payload.slug))).scalar_one_or_none():raise HTTPException(409,'链接名称已占用')
    await ensure_category(db,payload.category)
    obj.slug=payload.slug;obj.category=payload.category;obj.draft=payload.content.model_dump()
    await audit(db,actor,request,'save',obj);await commit(db);await db.refresh(obj)
    return out(obj,True)

@router.get('/entries/{ident}/revisions/{number}')
async def revision_draft(ident:str,number:int,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,ident);rev=await revision(db,obj,number)
    return rev.data

@router.post('/entries/{ident}/state/{action}')
async def state(ident:str,action:str,payload:Lock,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    if action not in ('publish','withdraw','archive','restore'):raise HTTPException(400,'操作不支持')
    obj=await locked(db,ident,payload.lock)
    if action=='publish':
        if obj.state=='archived':raise HTTPException(400,'请先恢复草稿')
        data=Content.model_validate(obj.draft).model_dump()
        if not data['files']:raise HTTPException(400,'请至少添加一个代码文件')
        obj.latest+=1;db.add(CodeRevision(entry_id=obj.id,number=obj.latest,data=copy.deepcopy(data)))
        obj.public_meta={k:data[k] for k in META};obj.state='published'
    else:
        obj.state='archived' if action=='archive' else 'draft'
        # Mirror removal is an external deployment; keep visible records until acknowledged.
    await audit(db,actor,request,action,obj);await commit(db);await db.refresh(obj)
    return out(obj,True)

class Category(BaseModel):
    model_config=ConfigDict(extra='forbid')
    path:str
    new_path:str=''
    @field_validator('path','new_path')
    @classmethod
    def valid(cls,v):return category_path(v) if v else ''

@router.post('/categories')
async def categories(payload:Category,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    if not payload.path:raise HTTPException(400,'请填写分类')
    if payload.new_path:
        rows=(await db.execute(select(CodeCategory))).scalars().all();paths={x.path for x in rows}
        affected=[x for x in rows if x.path==payload.path or x.path.startswith(payload.path+'/')]
        if not affected:raise HTTPException(404,'分类不存在')
        if payload.new_path.startswith(payload.path+'/'):raise HTTPException(400,'不能将分类移入其子分类')
        old={x.path for x in affected}
        for x in affected:
            new=category_path(payload.new_path+x.path[len(payload.path):])
            if new in paths-old:raise HTTPException(409,'目标分类已存在')
            x.path=new
        entries=(await db.execute(select(CodeEntry).with_for_update())).scalars().all()
        for x in entries:
            if x.category==payload.path or x.category.startswith(payload.path+'/'):x.category=payload.new_path+x.category[len(payload.path):];x.lock+=1
        await ensure_category(db,payload.new_path)
    else:await ensure_category(db,payload.path)
    await audit(db,actor,request,'category');await commit(db);return {'ok':True}

class Move(BaseModel):
    items:list[Lock]=Field(default_factory=list,max_length=100)
    ids:list[str]=Field(max_length=100)
    category:str=''
    @field_validator('category')
    @classmethod
    def valid(cls,v):return category_path(v) if v else ''

@router.post('/move')
async def move(payload:Move,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    if len(payload.ids)!=len(payload.items) or len(set(payload.ids))!=len(payload.ids):raise HTTPException(400,'选择的内容不正确')
    await ensure_category(db,payload.category)
    for ident,lock in zip(payload.ids,payload.items):
        obj=await locked(db,ident,lock.lock);obj.category=payload.category
    await audit(db,actor,request,'move');await commit(db);return {'ok':True}

@router.post('/import-zip')
async def import_zip(file:UploadFile,actor:User=Depends(owner)):
    data=await file.read(MAX_BYTES+1);skipped=[];files=unpack_zip(data,skipped)
    return {'files':files,'skipped':len(skipped)}

@router.post('/prepare-image')
async def prepare_demo_image(file:UploadFile,actor:User=Depends(owner)):
    from ...services.code_media import prepare_image
    raw=await file.read(6*1024*1024+1)
    if len(raw)>6*1024*1024:raise HTTPException(413,'原始图片最大6MB')
    return await asyncio.to_thread(prepare_image,raw)

@router.post('/entries/{ident}/shares',status_code=201)
async def share(ident:str,payload:ShareInput,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,ident,True);rev=await revision(db,obj,payload.revision)
    if payload.destination=='mirror':
        exists=(await db.execute(select(CodeMirror.id).where(CodeMirror.entry_id==obj.id,CodeMirror.revision==rev.number,CodeMirror.confirmed.is_(True)))).first()
        if not exists:raise HTTPException(400,'请先登记并确认该版本的镜像发布')
    objshare=CodeShare(entry_id=obj.id,**payload.model_dump());db.add(objshare);await db.flush()
    target=ORIGIN+'/api/v1/code/go/'+objshare.id
    objshare.short_url=await short_url(target,payload.label)
    await audit(db,actor,request,'share',obj);await commit(db)
    return {'id':objshare.id,'url':target,'short_url':objshare.short_url,'short_ready':bool(objshare.short_url)}

async def short_url(target,label):
    def create_short():
        body=json.dumps({'url':target,'expires_in':'never','source':'code-library','note':label}).encode()
        req=urllib.request.Request('http://harness-subdomain-short:8080/api/create',data=body,headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=5) as response:return json.load(response)
    try:
        result=await asyncio.to_thread(create_short);url=result.get('short','')
        if re.fullmatch(r'https://s\.platformharness\.ltd/[a-zA-Z0-9_-]{1,32}',url):return url
    except Exception:pass
    return ''

@router.post('/shares/{ident}/shorten')
async def retry_short(ident:str,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    s=await db.get(CodeShare,ident)
    if not s:raise HTTPException(404,'分享不存在')
    if not s.short_url:s.short_url=await short_url(ORIGIN+'/api/v1/code/go/'+s.id,s.label)
    await audit(db,actor,request,'share.shorten');await commit(db)
    return {'short_url':s.short_url,'ready':bool(s.short_url)}

@router.get('/shares/{ident}/short-stats')
async def short_stats(ident:str,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    s=await db.get(CodeShare,ident)
    if not s or not s.short_url:raise HTTPException(404,'尚未生成短链')
    short_id=s.short_url.rsplit('/',1)[-1]
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,32}',short_id):raise HTTPException(400,'短链标识不合法')
    def read():
        with urllib.request.urlopen('http://harness-subdomain-short:8080/api/item/'+short_id,timeout=5) as response:return json.load(response)
    try:d=await asyncio.to_thread(read)
    except Exception:raise HTTPException(503,'短链统计暂时不可用，请稍后再试')
    return {'hits':d.get('hits',0),'last_hit_at':d.get('last_hit_at')}

@router.post('/shares/{ident}/toggle')
async def toggle_share(ident:str,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    s=await db.get(CodeShare,ident)
    if not s:raise HTTPException(404,'分享不存在')
    s.enabled=not s.enabled;await audit(db,actor,request,'share.toggle');await commit(db);return {'enabled':s.enabled}

class MirrorInput(BaseModel):
    revision:int=Field(ge=1)
    url:str=Field(max_length=1000)
    confirmed:bool=False

@router.post('/entries/{ident}/mirrors')
async def mirror(ident:str,payload:MirrorInput,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    obj=await entry(db,ident);await revision(db,obj,payload.revision)
    url=mirror_url(payload.url)
    m=(await db.execute(select(CodeMirror).where(CodeMirror.entry_id==obj.id,CodeMirror.revision==payload.revision,CodeMirror.url==url))).scalar_one_or_none()
    if not m:m=CodeMirror(entry_id=obj.id,revision=payload.revision,url=url);db.add(m)
    m.confirmed=payload.confirmed;m.updated_at=datetime.now(timezone.utc)
    await audit(db,actor,request,'mirror.confirm',obj);await commit(db);return {'ok':True}

@router.get('/entries/{ident}/mirror.zip')
async def mirror_bundle(ident:str,v:int=Query(0,ge=0),actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    from ...services.code_mirror import bundle
    obj=await entry(db,ident,True);rev=await revision(db,obj,v)
    return Response(bundle(obj,rev),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="{obj.slug}-v{rev.number}-pages.zip"','Cache-Control':'no-store'})

@router.get('/stats')
async def stats(ident:str='',days:int=Query(30,ge=1,le=366),format:str='',actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    start=(datetime.now(timezone(timedelta(hours=8))).date()-timedelta(days=days-1)).isoformat()
    q=select(CodeMetric).where(CodeMetric.day>=start)
    if ident:q=q.where(CodeMetric.entry_id==ident)
    rows=(await db.execute(q)).scalars().all();totals={k:0 for k in KINDS};daily={};channels={};versions={}
    for x in rows:
        totals[x.kind]+=x.count
        for bucket,key in ((daily,x.day),(channels,x.share_id or 'direct'),(versions,str(x.revision) if ident else x.entry_id)):
            bucket.setdefault(key,{k:0 for k in KINDS})[x.kind]+=x.count
    shares=(await db.execute(select(CodeShare))).scalars().all();labels={s.id:s.label for s in shares}
    result={'totals':totals,'daily':[{'day':k,**v} for k,v in sorted(daily.items())],'channels':[{'id':k,'label':labels.get(k,'原网址 / 无有效渠道'),**v} for k,v in channels.items()],'versions':[{'id':k,**v} for k,v in versions.items()]}
    if format=='csv':return Response(csv_bytes([{'day':r.day,'entry_id':r.entry_id,'version':r.revision,'channel':labels.get(r.share_id,'原网址'),'kind':r.kind,'count':r.count} for r in rows],['day','entry_id','version','channel','kind','count']),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="code-stats.csv"','Cache-Control':'no-store'})
    return result

@router.get('/export')
async def export(actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    entries=(await db.execute(select(CodeEntry))).scalars().all();revisions=(await db.execute(select(CodeRevision))).scalars().all()
    data={'schema':'harness-code-library-v1','entries':[{'slug':x.slug,'category':x.category,'content':x.draft,'versions':[{'number':v.number,'content':v.data} for v in revisions if v.entry_id==x.id]} for x in entries]}
    return Response(json.dumps(data,ensure_ascii=False),media_type='application/json',headers={'Content-Disposition':'attachment; filename="code-library.json"','Cache-Control':'no-store'})

@router.post('/import')
async def import_library(file:UploadFile,request:Request,actor:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    raw=await file.read(16*1024*1024+1)
    if len(raw)>16*1024*1024:raise HTTPException(413,'迁移包最大16MB，可分批导入')
    try:
        data=json.loads(raw)
        if data.get('schema')!='harness-code-library-v1' or not isinstance(data.get('entries'),list) or len(data['entries'])>100:raise ValueError()
        validated=[]
        for x in data['entries']:
            draft=Save(slug=x['slug'],category=x.get('category',''),content=x['content'])
            versions=x.get('versions',[])
            if len(versions)>100:raise ValueError()
            checked=[Content.model_validate(v['content']).model_dump() for v in versions]
            validated.append((draft,checked))
        if len({x[0].slug for x in validated})!=len(validated):raise ValueError()
    except (ValueError,KeyError,TypeError):raise HTTPException(400,'迁移包格式不正确，未导入任何内容')
    conflicts=(await db.execute(select(CodeEntry.slug).where(CodeEntry.slug.in_([d.slug for d,_ in validated])))).scalars().all()
    if conflicts:raise HTTPException(409,'以下网址已存在，未覆盖任何内容：'+', '.join(conflicts[:10]))
    for d,versions in validated:
        await ensure_category(db,d.category)
        obj=CodeEntry(slug=d.slug,category=d.category,draft=d.content.model_dump(),state='draft',latest=len(versions));db.add(obj);await db.flush()
        for i,c in enumerate(versions,1):db.add(CodeRevision(entry_id=obj.id,number=i,data=c))
    await audit(db,actor,request,'import');await commit(db)
    return {'imported':len(validated),'message':'已导入为草稿，请预览并发布；分享及统计不自动跨站合并'}
