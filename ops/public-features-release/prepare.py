"""Task-specific coordinated application/proxy release. Defaults to prepare only."""
import datetime, hashlib, json, pathlib, subprocess, sys, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
WORK = ROOT / '.deploy-work/public-features-release'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'harness']
BACKEND = ['backend/app/main.py', 'backend/app/maintenance_middleware.py',
           'backend/app/routers/admin/settings.py', 'backend/app/routers/system.py',
           'backend/app/services/settings.py']
FRONTEND = ['App.vue', 'components/SiteFooter.vue', 'components/SiteNav.vue', 'router/index.js',
            'stores/site.js', 'views/DashboardView.vue', 'views/DocsView.vue', 'views/LandingView.vue',
            'views/PrivacyView.vue', 'views/admin/AdminSettingsView.vue']

def digest(p, normalize=False):
    data = p.read_bytes()
    return hashlib.sha256(data.replace(b'\r\n', b'\n') if normalize else data).hexdigest()

def main():
    assert sys.argv[1:] in ([], ['--prepare'], ['--deploy'])
    WORK.mkdir(parents=True, exist_ok=True)
    inspector = ROOT / 'ops/frontend-release/inspect_release.py'
    before = json.loads(subprocess.run(SSH + ['python3', '-'], input=inspector.read_text(encoding='utf-8'),
                       text=True, capture_output=True, check=True).stdout)
    assert before['access_mode'] == 'public' and before['health']['version'] == '0.19.2'
    assert before['disk_free_gb'] >= 4
    allowed = set(BACKEND + ['frontend/src/' + n for n in FRONTEND])
    for group in ('backend/app', 'frontend/src', 'frontend/public'):
        for name, sha in before['groups'][group].items():
            assert (ROOT/name).is_file(), 'Missing baseline source: ' + name
            if digest(ROOT/name, True) != sha:
                assert name in allowed, 'Unreviewed source difference: ' + name
    package = json.loads((ROOT/'frontend/package.json').read_text(encoding='utf-8'))
    lock = json.loads((ROOT/'frontend/package-lock.json').read_text(encoding='utf-8'))
    assert package['version'] == lock['version'] == lock['packages']['']['version'] == '0.27.0'
    assert 'VERSION = "0.20.0"' in (ROOT/'backend/app/main.py').read_text(encoding='utf-8')
    inputs = [ROOT/'frontend'/n for n in ('package.json', 'package-lock.json', 'index.html', 'vite.config.js', 'Dockerfile', 'nginx.conf')]
    for group in ('frontend/src', 'frontend/public'):
        inputs.extend(p for p in (ROOT/group).rglob('*') if p.is_file())
    assert (ROOT/'frontend/dist/index.html').stat().st_mtime_ns >= max(p.stat().st_mtime_ns for p in inputs)
    # Preserve a reviewable copy of the current protected nginx config; reject unrelated changes.
    live_nginx = subprocess.run(SSH + ['cat', '/app/harness/frontend/nginx.conf'], capture_output=True, check=True).stdout.replace(b'\r\n', b'\n')
    current = (ROOT/'frontend/nginx.conf').read_bytes().replace(b'\r\n', b'\n')
    start = current.index('    # 场景文件'.encode())
    end = current.index('    # 静态资源缓存'.encode())
    prior = current[:start] + current[end:]
    prior = prior.replace(b'    location / {\n        add_header Cache-Control "no-store" always;', b'    location / {')
    assert prior.strip() == live_nginx.strip(), 'Live nginx has additional changes; review before release'
    release = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d-%H%M%S')
    folder = WORK/release
    folder.mkdir()
    (folder/'before.json').write_text(json.dumps(before))
    (folder/'nginx.before.conf').write_bytes(live_nginx)
    sources = {p.relative_to(ROOT).as_posix(): digest(p) for p in inputs}
    sources.update({name: digest(ROOT/name) for name in BACKEND})
    assets = {p.relative_to(ROOT/'frontend/dist').as_posix(): digest(p) for p in (ROOT/'frontend/dist').rglob('*') if p.is_file()}
    manifest = {'release':release, 'source':sources, 'assets':assets, 'backend':BACKEND}
    (folder/'manifest.json').write_text(json.dumps(manifest))
    with tarfile.open(folder/'source.tar.gz', 'w:gz') as tar:
        for name in sorted(sources):
            tar.add(ROOT/name, arcname=name, recursive=False)
    print(json.dumps({'release':release, 'mode':'prepared', 'sources':len(sources), 'assets':len(assets)}), flush=True)
    if '--deploy' not in sys.argv:
        return
    remote = '/tmp/harness-features-' + release
    subprocess.run(SSH + ['mkdir', '-m', '700', remote], check=True)
    for name, path in {'source.tar.gz':folder/'source.tar.gz', 'manifest.json':folder/'manifest.json',
                       'before.json':folder/'before.json', 'inspect.py':inspector, 'deploy.sh':HERE/'deploy.sh',
                       'verify.py':HERE/'verify.py', 'candidate.py':HERE/'candidate.py'}.items():
        subprocess.run(['scp', '-q', '-o', 'BatchMode=yes', str(path), 'harness:' + remote + '/' + name], check=True)
    subprocess.run(SSH + ['bash', remote+'/deploy.sh', release], check=True)

if __name__ == '__main__':
    main()
