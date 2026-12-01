import hashlib
import json
import os
import pathlib
import shutil
import urllib.request
import subprocess

root = pathlib.Path('/app/harness')
os.chdir(root)
def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
result = {'groups': {}, 'files': {}}
for group in ['backend/app', 'backend/tests', 'db', 'frontend/src', 'frontend/public']:
    result['groups'][group] = {p.as_posix(): digest(p) for p in sorted(pathlib.Path(group).rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.pyo']}
for filename in ['backend/requirements.txt', 'backend/requirements-dev.txt', 'backend/Dockerfile']:
    result['files'][filename] = digest(pathlib.Path(filename))
result['protected'] = {name: hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest() for name in ['.env', 'frontend/nginx.conf', 'docker-compose.prod.yml', 'docker-compose.offline.yml', 'docker-compose.public.yml', 'offline_on.sh', 'offline_off.sh'] if pathlib.Path(name).is_file()}
for name in ['harness-frontend', 'harness-backend', 'harness-db', 'harness-status']:
    info = json.loads(subprocess.check_output(['docker', 'inspect', name], text=True))[0]
    if name == 'harness-frontend':
        files = info['Config']['Labels'].get('com.docker.compose.project.config_files', '').split(',')
        overlays = [pathlib.Path(value).name for value in files if pathlib.Path(value).name in ('docker-compose.offline.yml', 'docker-compose.public.yml')]
        result['access_mode'] = 'public' if overlays == ['docker-compose.public.yml'] else 'offline' if overlays == ['docker-compose.offline.yml'] else 'unknown'
    result[name] = {'id': info['Id'], 'image_id': info['Image'], 'image_name': info['Config']['Image'], 'state': info['State']['Status'], 'networks': list(info['NetworkSettings']['Networks']), 'ports': info['NetworkSettings']['Ports'], 'project': info['Config']['Labels'].get('com.docker.compose.project')}
result['disk_free_gb'] = round(shutil.disk_usage('/').free / 1024**3, 2)
result['health'] = json.load(urllib.request.urlopen('http://127.0.0.1:8080/api/v1/health',timeout=10))
result['public_interactions_enabled'] = json.load(urllib.request.urlopen('http://127.0.0.1:8080/api/v1/system/site', timeout=10))['public_interactions_enabled']
result['order_sync']={name:hashlib.sha256(pathlib.Path('/srv/subdomain-short/order-sync',name).read_bytes()).hexdigest() for name in ('sync.py','probe.py')}
result['mounts']={name:json.loads(subprocess.check_output(['docker','inspect',name],text=True))[0]['Mounts'] for name in ['harness-frontend','harness-backend']}
print(json.dumps(result))
