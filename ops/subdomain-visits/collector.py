#!/usr/bin/env python3
"""Host-only, bounded JSONL spool -> backend CLI. No network ingestion endpoint."""
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

ROOT=Path('/data/harness/subdomain-logs')
STATE=ROOT/'collector-state.json'
CURRENT=ROOT/'access.jsonl'
MAX_LINE=262144  # Allow JSON escaping of the existing nginx header-buffer limit.


def bounded_event(value):
    if not isinstance(value,dict):return None
    limits={'id':64,'time':64,'host':80,'ip':80,'peer':80,'method':16,'path':1024,'content_type':128,'ua':512}
    result={name:value.get(name,'')[:limit] if isinstance(value.get(name,''),str) else '' for name,limit in limits.items()}
    result['v']=value.get('v') if type(value.get('v')) is int else None
    result['status']=value.get('status') if type(value.get('status')) is int else None
    return result


def ingest(events,backlog):
    result=subprocess.run(['docker','exec','-i','harness-backend','python','-m','app.subdomain_log_cli'],
        input=json.dumps({'events':events,'backlog_bytes':backlog}),text=True,capture_output=True,timeout=25)
    if result.returncode:raise RuntimeError('Backend ingestion unavailable; offsets retained')
    value=json.loads(result.stdout)
    if value.get('processed')!=len(events):raise RuntimeError('Missing ingestion acknowledgement')
    return value


def save(state):
    pending=ROOT/'collector-state.pending';pending.write_text(json.dumps(state));pending.replace(STATE)


def key(path):
    stat=path.stat();return f'{stat.st_dev}:{stat.st_ino}'


def main():
    import fcntl
    os.umask(0o077)
    with (ROOT/'collector.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        state=json.loads(STATE.read_text()) if STATE.exists() else {'files':{},'malformed':0}
        started=time.monotonic();processed=0;calls=0
        paths=sorted(ROOT.glob('spool-*.jsonl'),key=lambda p:p.stat().st_mtime)+([CURRENT] if CURRENT.exists() else [])
        for path in paths:
            file_key=key(path);offset=state['files'].get(file_key,0)
            if offset>path.stat().st_size:offset=0
            with path.open('rb') as stream:
                stream.seek(offset)
                while calls<5 and time.monotonic()-started<45:
                    events=[];end=stream.tell();malformed=0
                    for _ in range(500):
                        position=stream.tell();line=stream.readline(MAX_LINE)
                        if not line:break
                        if not line.endswith(b'\n'):
                            stream.seek(position);break
                        try:events.append(bounded_event(json.loads(line)))
                        except (ValueError,UnicodeError):malformed+=1
                        end=stream.tell()
                    if end==offset:break
                    backlog=max(0,path.stat().st_size-end)
                    backlog+=sum(max(0,p.stat().st_size-state['files'].get(key(p),0))
                                 for p in paths if p!=path and p.exists())
                    result=ingest(events,backlog);calls+=1;processed+=result['inserted']
                    offset=end;state['files'][file_key]=offset;state['malformed']+=malformed;state['last_ok']=time.time();state.pop('error',None);save(state)
                    if offset>=path.stat().st_size:break
            if calls>=5 or time.monotonic()-started>=45:break
        # Heartbeat also distinguishes no traffic from a stopped collector in admin UI.
        backlog=sum(max(0,p.stat().st_size-state['files'].get(key(p),0)) for p in paths if p.exists())
        if calls<5:ingest([],backlog)
        state['last_ok']=time.time();state.pop('error',None);save(state)
        if CURRENT.exists() and (CURRENT.stat().st_size>=10*1024*1024 or (CURRENT.stat().st_size>0 and time.time()-CURRENT.stat().st_mtime>86400)):
            CURRENT.rename(ROOT/('spool-'+uuid.uuid4().hex+'.jsonl'))
            subprocess.run(['docker','exec','harness-frontend','nginx','-s','reopen'],check=True,capture_output=True,timeout=10)
        # Keep acknowledged rotated tails for two minutes after nginx has reopened.
        if CURRENT.exists():
            current_key=key(CURRENT)
            for path in ROOT.glob('spool-*.jsonl'):
                file_key=key(path)
                if file_key!=current_key and time.time()-path.stat().st_mtime>120 and state['files'].get(file_key,0)>=path.stat().st_size:
                    path.unlink();state['files'].pop(file_key,None)
            save(state)
        if processed:print(json.dumps({'inserted':processed,'backlog_bytes':backlog}),flush=True)


if __name__=='__main__':
    try:main()
    except Exception:
        # Never print raw rows, URLs, subprocess stderr, environment or credentials.
        print('Subdomain collection failed; unacknowledged offsets retained',flush=True)
        raise SystemExit(1)
