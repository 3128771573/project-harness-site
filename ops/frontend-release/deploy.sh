#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
release="${1:?release}"; version="${2:?version}"; backend_version="${3:?expected backend version}"
access_mode="${4:?access mode required}"
[[ "$access_mode" == offline || "$access_mode" == public ]] || exit 2
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ && "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$backend_version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
root=/app/harness
backup="/data/harness/backups/showcase-$release"
stage="/tmp/harness-showcase-$release"
web="harness-showcase-web-$release"
changed=0
compose=(docker compose -p harness -f "$root/docker-compose.prod.yml" -f "$root/docker-compose.$access_mode.yml")
mkdir "$backup" "$stage"
cd "$root"
cp "/tmp/showcase-before-$release.json" "$backup/before.json"
cp "/tmp/showcase-manifest-$release.json" "$backup/manifest.json"
cp "/tmp/deploy-showcase-$release.sh" "$backup/deploy.sh"
printf '%s\n' "$access_mode" > "$backup/access-mode"
check_baseline(){
  python3 /tmp/showcase-inspect-$release.py > "$stage/current.json"
  python3 - "$backup/before.json" "$stage/current.json" "$access_mode" <<'PY'
import json,sys
a,b=[json.load(open(p)) for p in sys.argv[1:3]]
assert a['access_mode']==sys.argv[3], 'Release cannot change access mode'
for key in ('access_mode','groups','files','protected','harness-frontend','harness-backend','harness-db','harness-status'):assert a[key]==b[key], 'Concurrent change: '+key
print('Preflight: source, configuration and containers unchanged',flush=True)
PY
}
check_baseline
sha256sum .env frontend/nginx.conf docker-compose.prod.yml docker-compose.offline.yml offline_on.sh offline_off.sh > "$backup/protected.sha256"
if [[ -f docker-compose.public.yml ]]; then sha256sum docker-compose.public.yml >> "$backup/protected.sha256"; fi
tar --exclude='*/node_modules' --exclude='*/.test-artifacts' -czf "$backup/frontend.tar.gz" frontend
docker exec harness-db pg_dump -U harness -d harness > "$backup/database.sql"
test -s "$backup/database.sql"
old_image="$(docker inspect -f '{{.Image}}' harness-frontend)"
if docker image inspect "$old_image" >/dev/null 2>&1; then docker tag "$old_image" "harness-frontend:rollback-$release"; else docker commit harness-frontend "harness-frontend:rollback-$release" >/dev/null; fi
cat > "$backup/rollback.sh" <<'ROLLBACK'
#!/usr/bin/env bash
set -Eeuo pipefail
backup="$(cd "$(dirname "$0")" && pwd)"; release="${backup##*/showcase-}"
root=/app/harness
if [[ -d "$backup/frontend-previous" ]]; then
  if [[ -d "$root/frontend" ]]; then mv "$root/frontend" "$backup/frontend-failed-$(date +%s)"; fi
  mv "$backup/frontend-previous" "$root/frontend"
fi
docker tag "harness-frontend:rollback-$release" harness-frontend:latest
cd "$root"
access_mode="$(cat "$backup/access-mode")"
[[ "$access_mode" == offline || "$access_mode" == public ]] || exit 2
docker compose -p harness -f docker-compose.prod.yml -f "docker-compose.$access_mode.yml" up -d --no-deps --no-build --force-recreate frontend
sha256sum -c "$backup/protected.sha256"
ROLLBACK
chmod 700 "$backup/rollback.sh"
finish(){
  status=$?; trap - EXIT
  if ((status!=0&&changed)); then echo 'Verification failed; restoring frontend'; bash "$backup/rollback.sh" || echo 'Rollback needs attention'; fi
  docker rm -f "$web" >/dev/null 2>&1 || true
  exit "$status"
}
trap finish EXIT
tar -xzf "/tmp/harness-showcase-$release.tar.gz" -C "$stage"
python3 - "$stage" "$backup/manifest.json" "$version" <<'PY'
import hashlib,json,pathlib,sys
stage=pathlib.Path(sys.argv[1]);manifest=json.load(open(sys.argv[2]))
for name,digest in manifest['source'].items():assert hashlib.sha256((stage/name).read_bytes()).hexdigest()==digest,name
assert json.load(open(stage/'frontend/package.json'))['version']==sys.argv[3]
print('Source manifest and version verified',flush=True)
PY
cp "$root/frontend/nginx.conf" "$stage/frontend/nginx.conf"
docker build --memory=900m -t "harness-frontend:showcase-$release" "$stage/frontend" > "$backup/build-frontend.log" 2>&1
echo 'Frontend candidate built'
network="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["harness-frontend"]["networks"][0])' "$backup/before.json")"
docker run -d --name "$web" --network "$network" --memory=96m -p 127.0.0.1:18080:8081 -v /etc/letsencrypt:/etc/letsencrypt:ro -v /var/www/certbot:/var/www/certbot:ro -v /data/harness/uploads:/usr/share/nginx/html/uploads:ro "harness-frontend:showcase-$release" >/dev/null
for attempt in {1..30}; do if curl -fsS http://127.0.0.1:18080/ >/dev/null 2>&1; then break; fi; sleep 1; done
verify(){
 python3 - "$backup/manifest.json" "$1" "$backend_version" <<'PY'
import hashlib,json,sys,urllib.request,urllib.error
base=sys.argv[2];manifest=json.load(open(sys.argv[1]))
enabled=json.load(urllib.request.urlopen(base+'/api/v1/system/site',timeout=10)).get('public_interactions_enabled',True)
def read(path,expected=200):
    try:
        r=urllib.request.urlopen(base+path,timeout=20);code=r.status;body=r.read()
    except urllib.error.HTTPError as e:
        code=e.code;body=e.read()
    assert code==expected,(path,code,expected)
    return body
for name,digest in manifest['assets'].items():
    if name.startswith('play/') and not enabled:read('/'+name,403)
    else:assert hashlib.sha256(read('/'+name)).hexdigest()==digest,name
protected=('/demo','/demo/ink','/lookup','/lookup/confirm','/orders','/orders/receipt')
for route in ['/privacy','/docs','/projects','/records','/not-a-page',*protected]:
    read(route,403 if not enabled and route in protected else 200)
health=json.load(urllib.request.urlopen(base+'/api/v1/health',timeout=10));assert health['version']==sys.argv[3]
print('Verified all '+str(len(manifest['assets']))+' frontend assets, routes and backend health',flush=True)
PY
}
verify http://127.0.0.1:18080
check_baseline
# Preserve the frontend container's existing runtime logs before replacing it. No log output to terminal.
docker logs --timestamps harness-frontend > "$backup/frontend-container.log" 2>&1
changed=1
mv "$root/frontend" "$backup/frontend-previous"
mv "$stage/frontend" "$root/frontend"
docker tag "harness-frontend:showcase-$release" harness-frontend:latest
"${compose[@]}" up -d --no-deps --no-build --force-recreate frontend
for attempt in {1..30}; do if curl -fsS http://127.0.0.1:8080/ >/dev/null 2>&1; then break; fi; sleep 1; done
verify http://127.0.0.1:8080
sha256sum -c "$backup/protected.sha256"
python3 /tmp/showcase-inspect-$release.py > "$backup/after.json"
python3 - "$backup/before.json" "$backup/after.json" <<'PY'
import json,sys
a,b=[json.load(open(p)) for p in sys.argv[1:]]
for key in ('access_mode','files','protected','harness-backend','harness-db','harness-status'):assert a[key]==b[key],key
for group in ('backend/app','backend/tests','db'):assert a['groups'][group]==b['groups'][group],group
assert a['harness-frontend']['ports']==b['harness-frontend']['ports']
assert b['harness-frontend']['state']=='running'
print('Backend/database containers, protected configuration and existing access mode preserved',flush=True)
PY
echo "Release $release complete; backup=$backup"
