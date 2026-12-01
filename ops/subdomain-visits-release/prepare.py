"""Scoped subdomain edge logs, 0.32.1/0.20.2 -> 0.33.0/0.20.3; default only prepares."""
import datetime,hashlib,importlib.util,json,pathlib,subprocess,sys,tarfile
ROOT=pathlib.Path(__file__).resolve().parents[2];HERE=pathlib.Path(__file__).resolve().parent
WORK=ROOT/'.deploy-work/subdomain-visits-release';SSH=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','harness']
BACKEND=['backend/app/main.py','backend/app/subdomain_models.py','backend/app/subdomain_log_cli.py','backend/app/services/subdomain_visits.py','backend/app/routers/admin/logs.py','backend/app/services/cleanup.py']
FRONTEND=['components/admin/AdminLogExplorer.vue','utils/logRecords.js','views/PrivacyView.vue']
EXTRA=['ops/subdomain-visits/collector.py','docker-compose.prod.yml']

def sha(path,normalized=False):
    data=path.read_bytes();return hashlib.sha256(data.replace(b'\r\n',b'\n') if normalized else data).hexdigest()
def main():
    assert sys.argv[1:] in ([],['--prepare'],['--deploy'])
    WORK.mkdir(parents=True,exist_ok=True)
    inspector=HERE/'inspect_release_snapshot.py'
    before=json.loads(subprocess.run(SSH+['python3','-'],input=inspector.read_text(encoding='utf-8'),text=True,capture_output=True,check=True).stdout)
    spec=importlib.util.spec_from_file_location('frontend_guards',ROOT/'ops/frontend-release/release.py');guards=importlib.util.module_from_spec(spec);spec.loader.exec_module(guards)
    assert guards.validate_access(before)=='public'
    assert before['health']['version']=='0.20.2' and before['disk_free_gb']>=4
    assert type(before['public_interactions_enabled']) is bool
    version=json.loads(subprocess.run(SSH+['cat','/app/harness/frontend/package.json'],capture_output=True,text=True,check=True).stdout)['version'];assert version=='0.32.1'
    allowed=set(BACKEND+['frontend/src/'+name for name in FRONTEND])
    for group in ['backend/app','frontend/src','frontend/public']:
        baseline=before['groups'][group]
        for name,digest in baseline.items():
            assert (ROOT/name).is_file(),'Missing baseline source: '+name
            if sha(ROOT/name,True)!=digest:assert name in allowed,'Unreviewed source change: '+name
        for path in (ROOT/group).rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix not in ['.pyc','.pyo']:
                name=path.relative_to(ROOT).as_posix();assert name in baseline or name in allowed,'Unreviewed new source: '+name
    # This task explicitly adds only sanitized logging plus one persistent log mount.
    import re
    for name in ['frontend/nginx.conf','docker-compose.prod.yml']:
        current=subprocess.run(SSH+['cat','/app/harness/'+name],capture_output=True,text=True,encoding='utf-8',check=True).stdout
        candidate=(ROOT/name).read_text(encoding='utf-8')
        if name.endswith('nginx.conf'):
            stripped=re.sub(r'map \$cf_edge \$subdomain_client_ip \{[\s\S]*?\}\nlog_format subdomain_edge[^\n]*\n\n','',candidate)
            stripped=stripped.replace('    access_log /var/log/nginx/subdomains/access.jsonl subdomain_edge buffer=32k flush=5s;\n','')
        else:stripped=candidate.replace('      - /data/harness/subdomain-logs:/var/log/nginx/subdomains\n','')
        assert stripped==current,'Unreviewed protected change: '+name

    package=json.loads((ROOT/'frontend/package.json').read_text(encoding='utf-8'));lock=json.loads((ROOT/'frontend/package-lock.json').read_text(encoding='utf-8'))
    assert package['version']==lock['version']==lock['packages']['']['version']=='0.33.0'
    assert 'VERSION = "0.20.3"' in (ROOT/'backend/app/main.py').read_text(encoding='utf-8')
    inputs=[ROOT/'frontend'/name for name in ['Dockerfile','.dockerignore','package.json','package-lock.json','index.html','vite.config.js','nginx.conf','check-sfc.mjs']]
    for group in ['frontend/src','frontend/public']:inputs.extend(p for p in (ROOT/group).rglob('*') if p.is_file())
    assert (ROOT/'frontend/dist/index.html').stat().st_mtime_ns>=max(p.stat().st_mtime_ns for p in inputs),'Rebuild frontend'
    release=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d-%H%M%S');folder=WORK/release;folder.mkdir()
    (folder/'before.json').write_text(json.dumps(before))
    sources={p.relative_to(ROOT).as_posix():sha(p) for p in inputs};sources.update({name:sha(ROOT/name) for name in BACKEND+EXTRA})
    assets={p.relative_to(ROOT/'frontend/dist').as_posix():sha(p) for p in (ROOT/'frontend/dist').rglob('*') if p.is_file()}
    (folder/'manifest.json').write_text(json.dumps({'release':release,'source':sources,'assets':assets,'backend':BACKEND,'extra':EXTRA}))
    with tarfile.open(folder/'source.tar.gz','w:gz') as archive:
        for name in sorted(sources):archive.add(ROOT/name,arcname=name,recursive=False)
    metadata={'release':release,'frontend_version':'0.33.0','backend_version':'0.20.3','mode':'prepared'}
    (WORK/'release.json').write_text(json.dumps(metadata));print(json.dumps({**metadata,'sources':len(sources),'assets':len(assets)}),flush=True)
    if '--deploy' not in sys.argv:return
    remote='/tmp/harness-subdomain-visits-'+release;subprocess.run(SSH+['mkdir','-m','700',remote],check=True)
    for name,path in {'source.tar.gz':folder/'source.tar.gz','manifest.json':folder/'manifest.json','before.json':folder/'before.json','inspect_release_snapshot.py':inspector,'deploy.sh':HERE/'deploy.sh','verify.py':HERE/'verify.py','candidate.py':HERE/'candidate.py','postdeploy.py':HERE/'postdeploy.py'}.items():
        source=path
        if path.suffix in ['.sh','.py']:
            source=folder/name;source.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
        subprocess.run(['scp','-q','-o','BatchMode=yes',str(source),'harness:'+remote+'/'+name],check=True)
    subprocess.run(SSH+['bash',remote+'/deploy.sh',release],check=True)
    metadata['mode']='deployed';(WORK/'release.json').write_text(json.dumps(metadata))
if __name__=='__main__':main()
