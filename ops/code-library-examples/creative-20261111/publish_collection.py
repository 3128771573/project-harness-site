"""Explicitly authorized one-time content publication, inside production backend.

Usage: python publish_collection.py /tmp/collection.json --check | --publish
Uses existing validated create/publish/share/audit operations. Creates no account
session and never changes existing content. This is not an application deployer.
"""
import asyncio,json,sys,hashlib
from pathlib import Path
from sqlalchemy import select,text
from starlette.requests import Request
from app.database import SessionLocal,engine
from app.code_schemas import Save,ShareInput
from app.code_models import CodeEntry,CodeShare
from app.routers.admin.code import create,state,share,Lock
from app.services.audit import record_audit

EXPECTED={'aurora-flow','harmonic-studio','pocket-pixel','pathfinding-lab','c-maze-forge','python-generative-posters'}
assert len(sys.argv)==3 and sys.argv[2] in ('--check','--publish')
raw=Path(sys.argv[1]).read_bytes();assert len(raw)<8*1024*1024
payloads=[Save.model_validate(p) for p in json.loads(raw)]
assert len(payloads)==6 and {p.slug for p in payloads}==EXPECTED
assert all(len(p.content.images)==1 and len(p.content.files)>=6 for p in payloads)

async def main():
    request=Request({'type':'http','method':'POST','path':'/operator/user-requested-creative-collection-20261111','headers':[],'client':('127.0.0.1',0)})
    async with SessionLocal() as guard:
        # One content publisher at a time. This lock does not change account sessions.
        assert (await guard.execute(text('SELECT pg_try_advisory_lock(11112026)'))).scalar(), 'Another collection publisher is running'
        try:
            async with SessionLocal() as db:
                # Validate every conflict before the first insert; never overwrite drafts.
                rows=(await db.execute(select(CodeEntry).where(CodeEntry.slug.in_(EXPECTED)))).scalars().all()
                by_slug={x.slug:x for x in rows}
                for payload in payloads:
                    old=by_slug.get(payload.slug)
                    if old and (old.draft!=payload.content.model_dump() or old.category!=payload.category or old.latest>1 or old.state=='archived' or (old.latest and old.state!='published')):
                        raise RuntimeError('Existing content differs or was withdrawn: '+payload.slug)
                print(json.dumps({'mode':'checked','new':6-len(rows),'existing_identical':len(rows),'sha256':hashlib.sha256(raw).hexdigest()}),flush=True)
                if sys.argv[2]=='--check':return
                for payload in payloads:
                    obj=by_slug.get(payload.slug)
                    if obj:
                        ident=obj.id
                        if obj.latest==0:await state(ident,'publish',Lock(lock=obj.lock),request,actor=None,db=db)
                    else:
                        result=await create(payload,request,actor=None,db=db);ident=result['id']
                        await state(ident,'publish',Lock(lock=result['lock']),request,actor=None,db=db)
                    label='代码游乐场首发·20261111'
                    existing=(await db.execute(select(CodeShare).where(CodeShare.entry_id==ident,CodeShare.label==label,CodeShare.revision==1))).scalars().first()
                    if existing:
                        if not existing.enabled:raise RuntimeError('Existing share was disabled; not changed')
                        shared={'id':existing.id,'short_url':existing.short_url}
                    else:
                        shared=await share(ident,ShareInput(label=label,revision=1,view='quick'),request,actor=None,db=db)
                    await record_audit(db,actor=None,action='code.collection.user_requested',resource=ident,detail='User explicitly requested several interesting high-quality projects; published this collection v1 via existing validation/publish/share operations. Source batch 20261111. No account session created.')
                    await db.commit()
                    print(json.dumps({'slug':payload.slug,'id':ident,'version':1,'files':len(payload.content.files),'images':1,'url':'https://platformharness.ltd/code/'+payload.slug,'share':shared},ensure_ascii=True),flush=True)
        finally:
            await guard.execute(text('SELECT pg_advisory_unlock(11112026)'))
    await engine.dispose()

asyncio.run(main())
