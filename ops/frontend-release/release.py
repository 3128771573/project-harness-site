"""Prepare a frontend-only release; upload/switch only with explicit --deploy.

Uses the project's existing SSH alias and tested candidate/backup/rollback flow.
No credentials are read from deployment notes, printed, or included in the archive.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
WORK=ROOT/'.deploy-work/frontend-release'
SSH=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','harness']


def validate_access(before):
    mode=before.get('access_mode','unknown')
    assert mode in ('offline','public'),'Unknown access mode; inspect active Compose files before publishing'
    frontend={'8081/tcp':[{'HostIp':'127.0.0.1','HostPort':'8080'}]}
    if mode=='public':
        assert 'docker-compose.public.yml' in before.get('protected',{}),'Public overlay is not protected'
        frontend['80/tcp']=[{'HostIp':'0.0.0.0','HostPort':'80'}]
        frontend['443/tcp']=[{'HostIp':'0.0.0.0','HostPort':'443'}]
    expected={'harness-frontend':frontend,'harness-status':{'80/tcp':[{'HostIp':'127.0.0.1','HostPort':'8082'}]},'harness-backend':{'8000/tcp':None},'harness-db':{'5432/tcp':None}}
    def normalized(ports):
        return {name:sorted((value['HostIp'],value['HostPort']) for value in bindings) if bindings else None for name,bindings in ports.items()}
    for name,ports in expected.items():
        actual=before[name]['ports']
        if name=='harness-frontend':
            actual={port:bindings for port,bindings in actual.items() if bindings}
        assert normalized(actual)==normalized(ports),f'Unexpected port mapping: {name}; review, do not loosen the check'
        assert before[name]['state']=='running',f'Container is not running: {name}'
    return mode


def prepare():
    frontend=ROOT/'frontend'
    package=json.loads((frontend/'package.json').read_text(encoding='utf-8'))
    lock=json.loads((frontend/'package-lock.json').read_text(encoding='utf-8'))
    version=package['version']
    assert re.fullmatch(r'\d+\.\d+\.\d+',version),'Use a release version x.y.z'
    assert lock['version']==version==lock['packages']['']['version'],'Package and lock versions differ'
    backend=re.search(r'^VERSION\s*=\s*"([0-9.]+)"',(ROOT/'backend/app/main.py').read_text(encoding='utf-8'),re.MULTILINE)
    assert backend and re.fullmatch(r'\d+\.\d+\.\d+',backend[1]),'Cannot determine expected backend version'
    backend_version=backend[1]
    dist=frontend/'dist'
    assert (dist/'index.html').is_file(),'Build frontend before preparing a release'
    inputs=[frontend/name for name in ['package.json','package-lock.json','index.html','vite.config.js']]
    for directory in ['src','public']:
        inputs.extend(p for p in (frontend/directory).rglob('*') if p.is_file())
    newest=max(p.stat().st_mtime_ns for p in inputs if p.is_file())
    assert (dist/'index.html').stat().st_mtime_ns>=newest,'Build is older than its inputs; rebuild frontend'
    release=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
    archive=WORK/f'harness-showcase-{release}.tar.gz'
    assert not archive.exists(),'Release ID already exists; retry with a new timestamp'
    inspector=(HERE/'inspect_release.py').read_text(encoding='utf-8')
    result=subprocess.run(SSH+['python3','-'],input=inspector,text=True,capture_output=True,check=True)
    before=json.loads(result.stdout)
    access_mode=validate_access(before)
    assert before['health']['version']==backend_version,'Backend differs from the reviewed frontend/API baseline'
    assert before['disk_free_gb']>=2,'Less than 2 GiB free; review capacity before release'
    (WORK/f'showcase-before-{release}.json').write_text(json.dumps(before),encoding='utf-8')
    manifest={}
    with tarfile.open(archive,'w:gz') as tar:
        for item in sorted(frontend.rglob('*')):
            if not item.is_file():continue
            parts=item.relative_to(frontend).parts
            if any(p.startswith('.') or p in ('node_modules','dist','__pycache__','venv') for p in parts):continue
            if item.name=='nginx.conf' or item.suffix=='.log':continue
            if len(parts)>1:
                assert parts[0] in ('src','public','tests'),f'Unreviewed frontend directory: {parts[0]}'
            else:
                assert parts[0] in ('Dockerfile','index.html','package.json','package-lock.json','vite.config.js','check-sfc.mjs'),f'Unreviewed frontend file: {parts[0]}'
            assert item.suffix.lower() not in ('.key','.pem','.p12','.pfx','.sql','.sqlite','.db'),f'Potential secret or data file: {item.name}'
            assert not item.is_symlink(),'Do not package symlinks'
            name=item.relative_to(ROOT).as_posix()
            tar.add(item,arcname=name,recursive=False)
            manifest[name]=hashlib.sha256(item.read_bytes()).hexdigest()
        item=frontend/'.dockerignore'
        tar.add(item,arcname='frontend/.dockerignore',recursive=False)
        manifest['frontend/.dockerignore']=hashlib.sha256(item.read_bytes()).hexdigest()
    assets={p.relative_to(dist).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in dist.rglob('*') if p.is_file()}
    (WORK/f'showcase-manifest-{release}.json').write_text(json.dumps({'source':manifest,'assets':assets}),encoding='utf-8')
    meta={'release':release,'archive':str(archive),'frontend_version':version,'backend_version':backend_version,'access_mode':access_mode}
    (WORK/'release.json').write_text(json.dumps(meta),encoding='utf-8')
    print(json.dumps({**meta,'source_files':len(manifest),'assets':len(assets),'disk_free_gb':before['disk_free_gb']},ensure_ascii=False),flush=True)
    return meta


def deploy(meta):
    release=meta['release']
    files={Path(meta['archive']):f'/tmp/harness-showcase-{release}.tar.gz',
           WORK/f'showcase-before-{release}.json':f'/tmp/showcase-before-{release}.json',
           WORK/f'showcase-manifest-{release}.json':f'/tmp/showcase-manifest-{release}.json',
           HERE/'deploy.sh':f'/tmp/deploy-showcase-{release}.sh',
           HERE/'inspect_release.py':f'/tmp/showcase-inspect-{release}.py',
           ROOT/'ops/deploy-with-maintenance.sh':f'/tmp/deploy-with-maintenance-{release}.sh'}
    for item,target in files.items():
        # Temporary normalized copies; never rewrite source/config while publishing.
        source=item
        if item.suffix in ('.sh','.py'):
            source=WORK/f'{release}-{item.name}'
            source.write_bytes(item.read_bytes().replace(b'\r\n',b'\n'))
        subprocess.run(['scp','-q','-o','BatchMode=yes','-o','ConnectTimeout=15',str(source),'harness:'+target],check=True)
    subprocess.run(SSH+['bash',f'/tmp/deploy-with-maintenance-{release}.sh',release,'--','bash',f'/tmp/deploy-showcase-{release}.sh',release,meta['frontend_version'],meta['backend_version'],meta['access_mode']],check=True)
    print('Frontend deployed. Perform browser acceptance, then update HANDOFF/README.',flush=True)


def main():
    if not __debug__:raise SystemExit('Do not disable release validation with -O/PYTHONOPTIMIZE')
    parser=argparse.ArgumentParser(description='Frontend-only release. Default/--prepare: read-only server checks plus local archive. --deploy: upload, maintenance, backup, candidate, switch and verify.')
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--prepare',action='store_true',help='prepare only; no remote upload or production changes (default)')
    action.add_argument('--deploy',action='store_true',help='perform an authorized frontend release; not a permission request')
    args=parser.parse_args()
    WORK.mkdir(parents=True,exist_ok=True)
    lock=WORK/'release.lock'
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise SystemExit('Another local release is active or left a lock. Inspect its process before removing the stale lock.')
    try:
        with os.fdopen(fd,'w') as stream:stream.write(str(os.getpid()))
        meta=prepare()
        if args.deploy:deploy(meta)
        else:print('Prepared only: no files uploaded, maintenance or containers changed.',flush=True)
    finally:lock.unlink(missing_ok=True)


if __name__=='__main__':main()
