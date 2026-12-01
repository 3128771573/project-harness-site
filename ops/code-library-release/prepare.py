"""Code library 0.35.1/0.20.3 -> 0.36.0/0.21.0 release; default is read-only preparation."""
import datetime,hashlib,importlib.util,json,pathlib,subprocess,sys,tarfile
ROOT=pathlib.Path(__file__).resolve().parents[2];HERE=pathlib.Path(__file__).resolve().parent
WORK=ROOT/'.deploy-work/code-library-release';SSH=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','harness']
BACKEND=['backend/app/main.py', 'backend/app/routers/admin/__init__.py', 'backend/app/services/cleanup.py', 'backend/app/code_models.py', 'backend/app/code_schemas.py', 'backend/app/routers/code.py', 'backend/app/routers/admin/code.py', 'backend/app/services/code_library.py', 'backend/app/services/code_mirror.py', 'backend/app/data/code_mirror/index.html', 'backend/app/data/code_mirror/style.css', 'backend/app/data/code_mirror/viewer.js', 'backend/app/data/code_mirror/_headers']
FRONTEND=['App.vue', 'components/SiteNav.vue', 'components/SiteSearch.vue', 'layouts/WorkspaceLayout.vue', 'router/index.js', 'utils/pageMetadata.js', 'views/LandingView.vue', 'views/PrivacyView.vue', 'components/code/CodeBlock.vue', 'components/code/CodeMarkdown.vue', 'views/CodeLibraryView.vue', 'views/CodeDetailView.vue', 'views/admin/AdminCodeView.vue', 'utils/codeLibrary.js', 'assets/code-library.css', 'assets/code-admin.css']

def sha(path,normalized=False):
    data=path.read_bytes();return hashlib.sha256(data.replace(b'\r\n',b'\n') if normalized else data).hexdigest()
def main():
    assert sys.argv[1:] in ([],['--prepare'],['--deploy'])
    WORK.mkdir(parents=True,exist_ok=True)
    inspector=HERE/'inspect_release_snapshot.py'
    before=json.loads(subprocess.run(SSH+['python3','-'],input=inspector.read_text(encoding='utf-8'),text=True,capture_output=True,check=True).stdout)
    spec=importlib.util.spec_from_file_location('frontend_guards',ROOT/'ops/frontend-release/release.py');guards=importlib.util.module_from_spec(spec);spec.loader.exec_module(guards)
    assert guards.validate_access(before)=='public'
    assert before['health']['version']=='0.20.3' and before['disk_free_gb']>=4
    assert type(before['public_interactions_enabled']) is bool
    version=json.loads(subprocess.run(SSH+['cat','/app/harness/frontend/package.json'],capture_output=True,text=True,check=True).stdout)['version'];assert version=='0.35.1'
    allowed=set(BACKEND+['frontend/src/'+name for name in FRONTEND])
    for group in ['backend/app','frontend/src','frontend/public']:
        baseline=before['groups'][group]
        for name,digest in baseline.items():
            assert (ROOT/name).is_file(),'Missing baseline source: '+name
            if sha(ROOT/name,True)!=digest:assert name in allowed,'Unreviewed source change: '+name
        for path in (ROOT/group).rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix not in ['.pyc','.pyo']:
                name=path.relative_to(ROOT).as_posix();assert name in baseline or name in allowed,'Unreviewed new source: '+name
    assert sha(ROOT/'frontend/nginx.conf')==before['protected']['frontend/nginx.conf'],'Protected proxy differs'
    package=json.loads((ROOT/'frontend/package.json').read_text(encoding='utf-8'));lock=json.loads((ROOT/'frontend/package-lock.json').read_text(encoding='utf-8'))
    assert package['version']==lock['version']==lock['packages']['']['version']=='0.36.0'
    assert 'VERSION = "0.21.0"' in (ROOT/'backend/app/main.py').read_text(encoding='utf-8')
    inputs=[ROOT/'frontend'/name for name in ['Dockerfile','.dockerignore','package.json','package-lock.json','index.html','vite.config.js','nginx.conf','check-sfc.mjs']]
    for group in ['frontend/src','frontend/public']:inputs.extend(p for p in (ROOT/group).rglob('*') if p.is_file())
    assert (ROOT/'frontend/dist/index.html').stat().st_mtime_ns>=max(p.stat().st_mtime_ns for p in inputs),'Rebuild frontend'
    release=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d-%H%M%S');folder=WORK/release;folder.mkdir()
    (folder/'before.json').write_text(json.dumps(before))
    sources={p.relative_to(ROOT).as_posix():sha(p) for p in inputs};sources.update({name:sha(ROOT/name) for name in BACKEND})
    assets={p.relative_to(ROOT/'frontend/dist').as_posix():sha(p) for p in (ROOT/'frontend/dist').rglob('*') if p.is_file()}
    (folder/'manifest.json').write_text(json.dumps({'release':release,'source':sources,'assets':assets,'backend':BACKEND}))
    with tarfile.open(folder/'source.tar.gz','w:gz') as archive:
        for name in sorted(sources):archive.add(ROOT/name,arcname=name,recursive=False)
    metadata={'release':release,'frontend_version':'0.36.0','backend_version':'0.21.0','mode':'prepared'}
    (WORK/'release.json').write_text(json.dumps(metadata));print(json.dumps({**metadata,'sources':len(sources),'assets':len(assets)}),flush=True)
    if '--deploy' not in sys.argv:return
    remote='/tmp/harness-code-library-'+release;subprocess.run(SSH+['mkdir','-m','700',remote],check=True)
    for name,path in {'source.tar.gz':folder/'source.tar.gz','manifest.json':folder/'manifest.json','before.json':folder/'before.json','inspect_release_snapshot.py':inspector,'deploy.sh':HERE/'deploy.sh','verify.py':HERE/'verify.py','candidate.py':HERE/'candidate.py'}.items():
        source=path
        if path.suffix in ['.sh','.py']:
            source=folder/name;source.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
        subprocess.run(['scp','-q','-o','BatchMode=yes',str(source),'harness:'+remote+'/'+name],check=True)
    subprocess.run(SSH+['bash',remote+'/deploy.sh',release],check=True)
    metadata['mode']='deployed';(WORK/'release.json').write_text(json.dumps(metadata))
if __name__=='__main__':main()
