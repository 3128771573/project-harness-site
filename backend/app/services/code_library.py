import asyncio, csv, hashlib, io, json, re, time, zipfile, base64
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from fastapi import HTTPException
from ..code_models import CodeEntry, CodeRevision, CodeShare, CodeMetric, CodeEventReceipt, CodeMirror
from ..code_schemas import Content, File, MAX_BYTES, MAX_FILES, MAX_FILE_BYTES
from .client import client_ip

ORIGIN='https://platformharness.ltd'
KINDS=('redirect','view','copy','download','run_click','mirror_download')
META=('title','summary','language','languages','platforms','target','difficulty','tags','series','series_order','pinned','sort_order','license')
_limits=OrderedDict()

def limit(request,group,maximum=120):
    key=hashlib.sha256((group+str(client_ip(request))).encode()).digest()
    now=time.monotonic();start,count=_limits.pop(key,(now,0))
    if now-start>=60:start,count=now,0
    _limits[key]=(start,count+1)
    while len(_limits)>4096:_limits.popitem(last=False)
    if count>=maximum:raise HTTPException(429,'操作较频繁，请稍后再试')

async def entry(db,ident,public=False):
    obj=(await db.execute(select(CodeEntry).where((CodeEntry.slug==ident)|(CodeEntry.id==ident)))).scalar_one_or_none()
    if not obj or (public and obj.state!='published'):raise HTTPException(404,'这份代码未公开或已经撤回')
    return obj

async def revision(db,obj,number=0):
    number=number or obj.latest
    row=(await db.execute(select(CodeRevision).where(CodeRevision.entry_id==obj.id,CodeRevision.number==number))).scalar_one_or_none()
    if not row:raise HTTPException(404,'这个发布版本不存在')
    return row

async def share_for(db,value,obj,number):
    if not value:return None
    s=await db.get(CodeShare,value)
    if not s or not s.enabled or s.entry_id!=obj.id or s.revision not in (0,number):return None
    return s

async def metric(db,obj,number,kind,share='',event_id=None):
    insert=pg_insert if db.get_bind().dialect.name=='postgresql' else sqlite_insert
    if event_id:
        got=await db.execute(insert(CodeEventReceipt).values(id=event_id).on_conflict_do_nothing(index_elements=['id']))
        if not got.rowcount:return False
    day=datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    statement=insert(CodeMetric).values(entry_id=obj.id,revision=number,share_id=share or '',day=day,kind=kind,count=1)
    statement=statement.on_conflict_do_update(index_elements=['entry_id','revision','share_id','day','kind'],set_={'count':CodeMetric.count+1})
    await db.execute(statement)
    return True

def unpack_zip(data,skipped=None):
    if len(data)>MAX_BYTES:raise HTTPException(413,'ZIP请控制在6MB以内')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members=z.infolist()
            if len(members)>1000:raise ValueError('目录或文件过多')
            files=[];size=0
            for item in members:
                if item.is_dir():continue
                if (item.external_attr>>16)&0o170000==0o120000:raise ValueError('不接受符号链接')
                if item.flag_bits&1:raise ValueError('不接受加密ZIP')
                parts=PurePosixPath(item.filename).parts
                # Generated binaries and dependency trees are not distributable source.
                if any(p.lower() in ('debug','release','build','dist','node_modules','.git','.venv','venv','__pycache__') for p in parts) or PurePosixPath(item.filename).suffix.lower() in ('.o','.obj','.elf','.axf','.bin','.exe','.dll','.a','.lib','.pyc','.png','.jpg','.jpeg','.webp','.pdf','.zip'):
                    if skipped is not None:skipped.append(item.filename)
                    continue
                size+=item.file_size
                if size>MAX_BYTES or item.file_size>MAX_FILE_BYTES or len(files)>=MAX_FILES:raise ValueError('最多300文件、单个1MB、总共6MB')
                files.append(File(path=item.filename,content=z.read(item).decode('utf-8-sig')).model_dump())
            if not files:raise ValueError('ZIP中没有源码')
            # Validate duplicates and selected main file as well as per-file paths.
            return Content(title='导入项目',files=files).model_dump()['files']
    except (ValueError,UnicodeError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as e:
        raise HTTPException(400,'无法导入ZIP：请使用UTF-8文本、项目内路径并移除密钥/依赖目录') from e

def project_zip(data):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for file in data['files']:z.writestr(file['path'],file['content'])
        names={f['path'].casefold() for f in data['files']}
        if 'readme.md' not in names and data.get('readme'):z.writestr('README.md',data['readme'])
        guide=data.get('guide',{})
        if 'harness-run-guide.txt' not in names:
            z.writestr('HARNESS-RUN-GUIDE.txt','\n\n'.join(k+'\n'+v for k,v in guide.items() if v))
        for im in data.get('images',[]):
            name='HARNESS-DEMO/'+im['id']+'.webp'
            if name.casefold() not in names:z.writestr(name,base64.b64decode(im['data']))
        if data.get('videos') and 'harness-demo-videos.txt' not in names:
            z.writestr('HARNESS-DEMO-VIDEOS.txt','\n\n'.join((v.get('title') or '演示视频')+'\n'+v['url'] for v in data['videos']))
    return out.getvalue()

def mirror_url(value):
    try:
        p=urlsplit(value)
        port=p.port
    except ValueError:raise HTTPException(400,'镜像地址不合法')
    if p.scheme!='https' or not p.hostname or not p.hostname.endswith('.pages.dev') or p.username or p.password or p.query or p.fragment or port not in (None,443) or len(value.encode('utf-8'))>1200:
        raise HTTPException(400,'镜像须为无查询参数的HTTPS Cloudflare Pages页面地址')
    return value.rstrip('/')+'/'

def csv_bytes(rows,fields):
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=fields);w.writeheader()
    for row in rows:
        w.writerow({k:('\t'+str(row.get(k,'')) if str(row.get(k,'')).startswith(('=','+','-','@')) else row.get(k,'')) for k in fields})
    return ('\ufeff'+out.getvalue()).encode()
