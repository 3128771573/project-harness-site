"""Host post-deploy: preserve printed short QR addresses and update lifecycle guard.

Only receipt QR targets are enriched. Never prints URLs, capabilities or order IDs.
"""
import fcntl, hashlib, importlib.util, json, os, pathlib, shutil, sqlite3, subprocess, sys, time
from contextlib import closing
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

BACKEND_CODE = '''
import asyncio,json,sys
from sqlalchemy import select,text
from app.database import SessionLocal,engine
from app.order_models import OrderRecord
from app.services.order_receipt import qr_token
async def main():
 items=json.load(sys.stdin);result=[]
 async with SessionLocal() as db:
  await db.execute(text("SET TRANSACTION READ ONLY"))
  rows=(await db.execute(select(OrderRecord.id,OrderRecord.number,OrderRecord.access_version,OrderRecord.query_enabled).where(OrderRecord.number.in_({x['number'] for x in items})))).all()
  rows={r.number:r for r in rows}
  for item in items:
   row=rows.get(item['number'])
   if row and row.query_enabled:result.append({'id':item['id'],'qr':qr_token(row)})
  await db.rollback()
 await engine.dispose()
 print(json.dumps(result))
asyncio.run(main())
'''


def main():
    stage,backup=map(pathlib.Path,sys.argv[1:])
    home=pathlib.Path('/srv/subdomain-short/order-sync')
    spec=importlib.util.spec_from_file_location('receipt_sync',stage/'ops/order-shortlink-sync/sync.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    os.umask(0o077)
    with (home/'sync.lock').open('a') as lock:
        for _ in range(60):
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:time.sleep(.5)
        else:raise RuntimeError('Existing sync is busy; nothing replaced')
        saved=backup/'order-sync-before';saved.mkdir(mode=0o700)
        for name in ('sync.py','probe.py'):
            shutil.copy2(home/name,saved/name)
        at=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        with closing(sqlite3.connect('/srv/subdomain-short/links.db',timeout=10)) as conn:
            conn.row_factory=sqlite3.Row
            with closing(sqlite3.connect(str(backup/'shortlinks.sqlite'))) as snapshot:
                conn.backup(snapshot);assert snapshot.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            candidates=[]
            for row in conn.execute("SELECT id,target FROM links WHERE source='orders-receipt' AND (expires_at IS NULL OR expires_at>?)",(at,)):
                key=module.target_key(row['id'],row['target'])
                if key and key['kind']=='receipt' and not key.get('qr_hash'):candidates.append((row['id'],row['target'],key['number']))
            returned=[]
            for start in range(0,len(candidates),200):
                items=[{'id':r[0],'number':r[2]} for r in candidates[start:start+200]]
                result=subprocess.run(['docker','exec','-i','harness-backend','python','-c',BACKEND_CODE],input=json.dumps(items),capture_output=True,text=True,timeout=30)
                if result.returncode:raise RuntimeError('Receipt target enrichment failed; original links retained')
                returned.extend(json.loads(result.stdout))
            tokens={r['id']:r['qr'] for r in returned}
            count=0
            with conn:
                for ident,target,_ in candidates:
                    if ident not in tokens:continue
                    url=urlsplit(target);values=parse_qsl(url.fragment,keep_blank_values=True);values.append(('qr',tokens[ident]))
                    updated=urlunsplit((url.scheme,url.netloc,url.path,url.query,urlencode(values)))
                    count+=conn.execute('UPDATE links SET target=? WHERE id=? AND target=?',(updated,ident,target)).rowcount
            for name in ('sync.py','probe.py'):
                pending=home/(name+'.pending');shutil.copy2(stage/'ops/order-shortlink-sync'/name,pending);pending.chmod(0o600);pending.replace(home/name)
            # Application-copy source remains reviewable without modifying unrelated ops files.
            deployed=pathlib.Path('/app/harness/ops/order-shortlink-sync');deployed.mkdir(parents=True,exist_ok=True)
            for name in ('sync.py','probe.py'):shutil.copy2(home/name,deployed/name)
    subprocess.run(['/usr/bin/python3',str(home/'sync.py')],check=True)
    state=json.loads((home/'state.json').read_text());assert state['ok']
    summary={'receipt_shortlinks_upgraded':count,'sync':state}
    (backup/'receipt-upgrade.json').write_text(json.dumps(summary))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':main()
