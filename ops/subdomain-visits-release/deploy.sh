#!/usr/bin/env bash
# Coordinated subdomain-visits release. Does not modify port overlays or production secrets.
set -Eeuo pipefail
umask 077
release="${1:?release}"
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ ]] || exit 2
root=/app/harness
input="/tmp/harness-subdomain-visits-$release"
stage="$input/candidate"
backup="/data/harness/backups/subdomain-visits-$release"
net="harness-subdomain-visits-$release"
pg="subdomain-visits-pg-$release"; api="subdomain-visits-api-$release"; web="subdomain-visits-web-$release"
changed=0; verified=0; maintenance=0
exec 9>/data/harness/deploy-maintenance.lock
flock -n 9 || { echo 'Another deployment holds the lock'; exit 1; }
live_mode="$(python3 -c "import json,sys;print('on' if json.load(open(sys.argv[1]))['public_interactions_enabled'] else 'off')" "$input/before.json")"
compose=(docker compose -p harness -f "$root/docker-compose.prod.yml" -f "$root/docker-compose.public.yml")
check_baseline(){
 python3 "$input/inspect_release_snapshot.py" > "$input/current.json"
 python3 - "$input/before.json" "$input/current.json" <<'PY'
import json,sys
a,b=[json.load(open(p)) for p in sys.argv[1:]]
assert a['access_mode']==b['access_mode']=='public'
for key in ('groups','files','protected','harness-frontend','harness-backend','harness-db','harness-status','public_interactions_enabled','order_sync','mounts'):
    assert a[key]==b[key], 'Concurrent change: '+key
print('Source, public mappings and protected configuration baseline verified',flush=True)
PY
}
check_baseline
mkdir "$backup" "$stage"
cp "$input/before.json" "$input/manifest.json" "$input/deploy.sh" "$backup/"
cd "$root"
sha256sum .env docker-compose.offline.yml docker-compose.public.yml offline_on.sh offline_off.sh > "$backup/protected.sha256"
cp .env "$backup/environment.snapshot"
cp frontend/nginx.conf "$backup/nginx.before.conf"
cp docker-compose.prod.yml "$backup/compose.before.yml"
test ! -e /etc/cron.d/harness-subdomain-visits
tar --exclude='*/node_modules' --exclude='*/.test-artifacts' --exclude='*/dist' -czf "$backup/frontend.tar.gz" frontend
tar --exclude='*/__pycache__' -czf "$backup/backend-app.tar.gz" backend/app
docker exec harness-db pg_dump -U harness -d harness > "$backup/database.sql"
test -s "$backup/database.sql"
for service in frontend backend; do
 old="$(docker inspect -f '{{.Image}}' "harness-$service")"
 docker tag "$old" "harness-$service:rollback-$release"
done
cat > "$backup/rollback.sh" <<'ROLLBACK'
#!/usr/bin/env bash
set -Eeuo pipefail
backup="$(cd "$(dirname "$0")" && pwd)"; release="${backup##*/subdomain-visits-}"
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ ]] || exit 2
root=/app/harness
for part in frontend backend-app; do
 target="$root/frontend"; [[ "$part" == backend-app ]] && target="$root/backend/app"
 if [[ -d "$backup/$part-previous" ]]; then
   [[ ! -d "$target" ]] || mv "$target" "$backup/$part-failed-$(date +%s)"
   mv "$backup/$part-previous" "$target"
 fi
done
for service in backend frontend; do docker tag "harness-$service:rollback-$release" "harness-$service:latest"; done
cp "$backup/compose.before.yml" "$root/docker-compose.prod.yml"
if [[ -f /etc/cron.d/harness-subdomain-visits ]]; then
 cmp /etc/cron.d/harness-subdomain-visits "$backup/collector.cron"
 mv /etc/cron.d/harness-subdomain-visits "$backup/collector.cron.disabled"
fi
cd "$root"
docker compose -p harness -f docker-compose.prod.yml -f docker-compose.public.yml up -d --no-deps --no-build --force-recreate backend frontend
sha256sum -c "$backup/protected.sha256"
echo 'Application restored; database not restored; maintenance requires verified recovery before closing.'
ROLLBACK
chmod 700 "$backup/rollback.sh"
finish(){
 result=$?; trap - EXIT
 if ((result!=0)); then
  for c in "$web" "$api" "$pg"; do docker logs --tail 120 "$c" > "$backup/$c.log" 2>&1 || true; done
 fi
 if ((result!=0&&changed&&!verified)); then bash "$backup/rollback.sh" || echo 'Rollback requires attention'; fi
 for c in "$web" "$api" "$pg"; do docker rm -f "$c" >/dev/null 2>&1 || true; done
 docker network rm "$net" >/dev/null 2>&1 || true
 if ((result!=0&&maintenance)); then echo 'This release maintenance remains enabled; do not clear other rules.'; fi
 exit "$result"
}
trap finish EXIT
mkdir "$stage/backend"
cp backend/Dockerfile backend/requirements.txt "$stage/backend/"
cp -a backend/app "$stage/backend/app"
tar -xzf "$input/source.tar.gz" -C "$stage"
python3 - "$stage" "$input/manifest.json" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]); m=json.load(open(sys.argv[2]))
for name,digest in m['source'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
print('Candidate input manifest verified',flush=True)
PY
docker build --memory=900m -t "harness-backend:subdomain-visits-$release" "$stage/backend" > "$backup/build-backend.log" 2>&1
echo 'Backend candidate built'
docker build --memory=900m -t "harness-frontend:subdomain-visits-$release" "$stage/frontend" > "$backup/build-frontend.log" 2>&1
echo 'Frontend candidate built'
docker network create --internal "$net" >/dev/null
python3 - "$input" <<'PY'
import base64,pathlib,secrets,sys
p=pathlib.Path(sys.argv[1]); password=secrets.token_urlsafe(24)
(p/'qa-db.env').write_text('POSTGRES_USER=feature_qa\nPOSTGRES_DB=feature_qa\nPOSTGRES_PASSWORD='+password+'\n')
(p/'qa-app.env').write_text('DATABASE_URL=postgresql+asyncpg://feature_qa:'+password+'@pg:5432/feature_qa\nJWT_SECRET='+secrets.token_urlsafe(40)+'\nORDER_DATA_KEY='+base64.b64encode(secrets.token_bytes(32)).decode()+'\nSUPERADMIN_USERNAME=feature_qa_owner\nSUPERADMIN_PASSWORD=Qa!'+secrets.token_urlsafe(20)+'\nUPLOAD_DIR=/app/uploads\nVISIT_LOG_ENABLED=false\n')
PY
# DNS-only placeholders for unchanged test vhosts; candidate checks use only the main vhost.
docker run -d --name "$pg" --network "$net" --network-alias pg --network-alias harness-subdomain-test --network-alias harness-subdomain-stats --memory=192m --tmpfs /var/lib/postgresql/data:rw --env-file "$input/qa-db.env" postgres:16-alpine -c shared_buffers=16MB -c max_connections=15 >/dev/null
ready=0
for attempt in {1..40}; do if docker exec "$pg" pg_isready -U feature_qa -d feature_qa >/dev/null 2>&1; then ready=1; break; fi; sleep 1; done
((ready))
mkdir -p "$input/qa-uploads" "$input/qa-edge-logs"
chmod 700 "$input/qa-edge-logs"
chmod 755 "$input/qa-uploads"
docker run -d --name "$api" --network "$net" --network-alias backend --memory=256m -v "$input/qa-uploads:/app/uploads" -v "$input/qa-edge-logs:/tmp/edge-logs:ro" --env-file "$input/qa-app.env" "harness-backend:subdomain-visits-$release" >/dev/null
ready=0
for attempt in {1..40}; do if docker exec "$api" python -c 'import urllib.request;urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health",timeout=2)' >/dev/null 2>&1; then ready=1; break; fi; sleep 1; done
((ready))
docker run -d --name "$web" --network "$net" --network-alias web --memory=96m -v "$input/qa-uploads:/usr/share/nginx/html/uploads:ro" -v "$input/qa-edge-logs:/var/log/nginx/subdomains" -v /etc/letsencrypt:/etc/letsencrypt:ro -v /var/www/certbot:/var/www/certbot:ro "harness-frontend:subdomain-visits-$release" >/dev/null
docker exec "$web" nginx -t
ready=0
for attempt in {1..30}; do if docker exec "$web" wget -q -O /dev/null http://127.0.0.1/ >/dev/null 2>&1; then ready=1; break; fi; sleep 1; done
((ready))
docker cp "$input/manifest.json" "$api:/tmp/feature-manifest.json"
docker exec -i -e QA_MODE=on "$api" python - < "$input/candidate.py"
docker exec -i "$api" python - http://web /tmp/feature-manifest.json on < "$input/verify.py"
docker exec -i -e QA_MODE=off "$api" python - < "$input/candidate.py"
docker exec -i "$api" python - http://web /tmp/feature-manifest.json off < "$input/verify.py"
# Free candidate memory before replacing the live services.
docker rm -f "$web" "$api" "$pg" >/dev/null
docker network rm "$net" >/dev/null
check_baseline
docker logs --timestamps harness-frontend > "$backup/frontend-container.log" 2>&1
docker logs --timestamps harness-backend > "$backup/backend-container.log" 2>&1
docker exec harness-backend python -m app.maintenance_cli begin "$release"
maintenance=1
changed=1
cp "$stage/docker-compose.prod.yml" "$root/docker-compose.prod.yml"
mkdir -p /data/harness/subdomain-logs
chmod 700 /data/harness/subdomain-logs
mv "$root/backend/app" "$backup/backend-app-previous"
mv "$stage/backend/app" "$root/backend/app"
mv "$root/frontend" "$backup/frontend-previous"
mv "$stage/frontend" "$root/frontend"
for service in backend frontend; do docker tag "harness-$service:subdomain-visits-$release" "harness-$service:latest"; done
"${compose[@]}" up -d --no-deps --no-build --force-recreate backend
ready=0
for attempt in {1..40}; do if docker exec harness-backend python -c 'import json,urllib.request;assert json.load(urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health",timeout=2))["version"]=="0.20.3"' >/dev/null 2>&1; then ready=1; break; fi; sleep 1; done
((ready))
"${compose[@]}" up -d --no-deps --no-build --force-recreate frontend
ready=0
for attempt in {1..30}; do if curl -fsS http://127.0.0.1:8080/ >/dev/null 2>&1; then ready=1; break; fi; sleep 1; done
((ready))
python3 "$input/verify.py" http://127.0.0.1:8080 "$input/manifest.json" "$live_mode"
python3 "$input/postdeploy.py" "$stage" "$backup"
sha256sum -c "$backup/protected.sha256"
python3 "$input/inspect_release_snapshot.py" > "$backup/after.json"
python3 - "$backup/before.json" "$backup/after.json" "$input/manifest.json" <<'PY'
import hashlib,json,pathlib,sys
a,b,m=[json.load(open(p)) for p in sys.argv[1:]]
for key in ('access_mode','harness-db','harness-status','files','public_interactions_enabled'):assert a[key]==b[key],key
for name,sha in a['protected'].items():
    if name not in ('frontend/nginx.conf','docker-compose.prod.yml'):assert b['protected'][name]==sha,name
for name in ('frontend/nginx.conf','docker-compose.prod.yml'):assert b['protected'][name]==m['source'][name],name
for name in ('harness-frontend','harness-backend'):
    assert a[name]['ports']==b[name]['ports'] and b[name]['state']=='running',name
for name,sha in a['groups']['backend/app'].items():
    if name not in m['backend']:assert b['groups']['backend/app'][name]==sha,name
assert a['groups']['db']==b['groups']['db']
assert a['order_sync']==b['order_sync']
old={(r['Source'],r['Destination'],r['RW']) for r in a['mounts']['harness-frontend']}
new={(r['Source'],r['Destination'],r['RW']) for r in b['mounts']['harness-frontend']}
assert new-old=={('/data/harness/subdomain-logs','/var/log/nginx/subdomains',True)}
assert old<=new and a['mounts']['harness-backend']==b['mounts']['harness-backend']
print('Existing public ports, secrets, database/status containers and unrelated backend files preserved',flush=True)
PY
verified=1
docker exec harness-backend python -m app.maintenance_cli end "$release"
maintenance=0
python3 "$input/verify.py" http://127.0.0.1:8080 "$input/manifest.json" "$live_mode"
echo "Release $release complete; backup=$backup; existing public-interaction state preserved"
