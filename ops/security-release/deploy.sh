#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
release="${1:?release required}"
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ ]] || exit 2
profile="${2:?release profile required}"
case "$profile" in
    hardening) before_version=0.22.0; after_version=0.23.0; candidate=verify_candidate.py ;;
    mfa) before_version=0.23.0; after_version=0.24.0; candidate=verify_mfa.py ;;
    passkeys) before_version=0.24.0; after_version=0.25.0; candidate=verify_passkeys.py ;;
    *) exit 2 ;;
esac
root=/app/harness
work="/tmp/harness-security-$release"
backup="/data/harness/backups/security-$release"
stage="$work/stage"
network="harness-security-$release"
pg="$network-pg"; api="$network-api"; web="$network-web"
compose=(docker compose -p harness -f "$root/docker-compose.prod.yml" -f "$root/docker-compose.public.yml")
maintenance=0; changed=0
exec 9>/data/harness/deploy-maintenance.lock
flock -n 9 || { echo 'Another release holds the lock'; exit 1; }
cd "$root"
python3 "$work/inspect_release.py" > "$work/current.json"
python3 - "$work/current.json" "$before_version" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
assert state["access_mode"] == "public" and state["health"]["version"] == sys.argv[2]
assert state["disk_free_gb"] >= 2
assert all(state[name]["state"] == "running" for name in ("harness-frontend", "harness-backend", "harness-db", "harness-status"))
expected = {
    "443/tcp": [{"HostIp": "0.0.0.0", "HostPort": "443"}],
    "80/tcp": [{"HostIp": "0.0.0.0", "HostPort": "80"}, {"HostIp": "127.0.0.1", "HostPort": "8080"}],
}
if sys.argv[2] in {"0.23.0", "0.24.0"}:
    expected["8081/tcp"] = [expected["80/tcp"].pop()]
assert state["harness-frontend"]["ports"] == expected
assert state["harness-backend"]["ports"] == {"8000/tcp": None}
assert state["harness-db"]["ports"] == {"5432/tcp": None}
PY
mkdir "$backup" "$stage"
cp "$work/current.json" "$backup/before.json"
sha256sum -c "$work/protected-baseline.sha256"
mkdir "$stage/backend" "$stage/frontend"
cp -a backend/app backend/Dockerfile backend/requirements.txt "$stage/backend/"
cp -a frontend/src frontend/public frontend/Dockerfile frontend/.dockerignore frontend/index.html frontend/package.json frontend/package-lock.json frontend/vite.config.js "$stage/frontend/"
cp frontend/nginx.conf "$stage/frontend/"
tar -xzf "$work/change.tar.gz" -C "$stage"
(cd "$stage"; sha256sum -c --quiet "$work/manifest.sha256")
# Prior source updates used a private umask. Public assets must remain readable to nginx workers.
chmod -R a+rX "$stage/frontend/public"

cat > "$backup/rollback.sh" <<'ROLLBACK'
#!/usr/bin/env bash
set -Eeuo pipefail
backup="$(cd "$(dirname "$0")" && pwd)"
release="${backup##*/security-}"
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ ]] || exit 2
cd /app/harness
if [[ -f "$backup/mfa-release" ]]; then
  pg=(docker exec harness-db psql -X -qAt -U harness -d harness -v ON_ERROR_STOP=1)
  mfa_table="$("${pg[@]}" -c "SELECT to_regclass('public.account_mfa')")"
  if [[ -n "$mfa_table" ]]; then
    rollback_safe="$("${pg[@]}" -c 'SELECT NOT EXISTS (SELECT 1 FROM public.account_mfa WHERE secret IS NOT NULL)')"
    [[ "$rollback_safe" == t ]] || { echo 'Authenticator accounts exist. Rollback requires an MFA-capable image.'; exit 1; }
  fi
fi
if [[ -f "$backup/passkeys-release" ]]; then
  pg=(docker exec harness-db psql -X -qAt -U harness -d harness -v ON_ERROR_STOP=1)
  passkey_table="$("${pg[@]}" -c "SELECT to_regclass('public.account_passkeys')")"
  if [[ -n "$passkey_table" ]]; then
    rollback_safe="$("${pg[@]}" -c 'SELECT NOT EXISTS (SELECT 1 FROM public.account_passkeys)')"
    [[ "$rollback_safe" == t ]] || { echo 'Passkeys exist. Rollback requires a passkey-capable image.'; exit 1; }
  fi
fi
tar -xzf "$backup/previous-files.tar.gz"
while IFS= read -r path; do
  [[ "$path" =~ ^(frontend/|backend/|ops/) && "$path" != *..* ]] || exit 2
  rm -f -- "$path"
done < "$backup/added-files.txt"
for service in backend frontend; do
  docker tag "harness-$service:rollback-$release" "harness-$service:latest"
done
docker compose -p harness -f docker-compose.prod.yml -f docker-compose.public.yml up -d --no-deps --no-build --force-recreate backend frontend
echo 'Application and proxy configuration restored. Additive tables and catalog rows are retained.'
ROLLBACK
chmod 700 "$backup/rollback.sh"
if [[ "$profile" == mfa ]]; then touch "$backup/mfa-release"; fi
if [[ "$profile" == passkeys ]]; then touch "$backup/passkeys-release"; fi

finish() {
  local result=$?
  trap - EXIT
  if ((result != 0)); then
    if ((changed)); then bash "$backup/rollback.sh" || echo 'Rollback requires attention'; fi
    if ((maintenance)); then echo 'Release maintenance remains enabled pending owner review'; fi
  fi
  for container in "$web" "$api" "$pg"; do docker rm -f "$container" >/dev/null 2>&1 || true; done
  docker network rm "$network" >/dev/null 2>&1 || true
  rm -f "$work/qa-db.env" "$work/qa-api.env"
  exit "$result"
}
trap finish EXIT

docker build --memory=900m -t "harness-backend:security-$release" "$stage/backend" > "$backup/build-backend.log" 2>&1
docker build --memory=900m -t "harness-frontend:security-$release" "$stage/frontend" > "$backup/build-frontend.log" 2>&1
echo 'Built isolated security candidates'
docker network create --internal "$network" >/dev/null
python3 - "$work" <<'PY'
import base64, pathlib, secrets, sys
path = pathlib.Path(sys.argv[1])
password = secrets.token_urlsafe(24)
(path/'qa-db.env').write_text(f'POSTGRES_USER=qa\nPOSTGRES_DB=qa\nPOSTGRES_PASSWORD={password}\n')
(path/'qa-api.env').write_text(
    f'DATABASE_URL=postgresql+asyncpg://qa:{password}@pg:5432/qa\n'
    'JWT_SECRET='+secrets.token_urlsafe(40)+'\nORDER_DATA_KEY='+base64.b64encode(secrets.token_bytes(32)).decode()+
    '\nSUPERADMIN_USERNAME=security_qa_owner\nSUPERADMIN_PASSWORD=Qa!'+secrets.token_urlsafe(22)+
    '\nUPLOAD_DIR=/app/uploads\nVISIT_LOG_ENABLED=false\n')
PY
wait_for() {
  local attempts="$1"; shift
  for ((i=0; i<attempts; i++)); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  return 1
}
docker run -d --name "$pg" --network "$network" --network-alias pg --network-alias harness-subdomain-test --memory=192m --tmpfs /var/lib/postgresql/data:rw --env-file "$work/qa-db.env" postgres:16-alpine -c shared_buffers=16MB -c max_connections=15 >/dev/null
wait_for 45 docker exec "$pg" pg_isready -U qa -d qa
mkdir -p "$work/uploads/avatars" "$work/uploads/records"
chmod 755 "$work/uploads" "$work/uploads/avatars" "$work/uploads/records"
cp "$stage/frontend/public/avatar-placeholder.png" "$work/uploads/avatars/test.png"
cp "$stage/frontend/public/avatar-placeholder.png" "$work/uploads/records/test.png"
printf 'Inert fixture\n' > "$work/uploads/avatars/test.html"
chmod 644 "$work/uploads/avatars/"* "$work/uploads/records/test.png"
docker run -d --name "$api" --network "$network" --network-alias backend --memory=256m -v "$work/uploads:/app/uploads" --env-file "$work/qa-api.env" "harness-backend:security-$release" >/dev/null
wait_for 45 docker exec "$api" python -c 'from urllib.request import urlopen;urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2)'
docker run -d --name "$web" --network "$network" --network-alias web --memory=96m -v "$work/uploads:/usr/share/nginx/html/uploads:ro" -v /etc/letsencrypt:/etc/letsencrypt:ro "harness-frontend:security-$release" >/dev/null
docker exec "$web" nginx -t
wait_for 30 docker exec "$web" wget -q -O /dev/null http://127.0.0.1:8081/
docker exec -i "$api" python - http://web https://web http://web:8081 candidate "$after_version" < "$work/verify.py"
docker cp "$work/verify.py" "$api:/tmp/verify-security.py"
docker exec -i "$api" python - < "$work/$candidate"
docker rm -f "$web" "$api" "$pg" >/dev/null
docker network rm "$network" >/dev/null

python3 "$work/inspect_release.py" > "$work/pre-switch.json"
python3 - "$backup/before.json" "$work/pre-switch.json" <<'PY'
import json, sys
before, current = (json.load(open(path)) for path in sys.argv[1:])
before.pop('disk_free_gb')
current.pop('disk_free_gb')
assert before == current, 'Production baseline changed after candidate testing'
PY
: > "$backup/added-files.txt"
: > "$backup/existing-files.txt"
while IFS= read -r path; do
  if [[ -f "$path" ]]; then echo "$path" >> "$backup/existing-files.txt"
  else echo "$path" >> "$backup/added-files.txt"; fi
done < "$work/paths.txt"
tar -czf "$backup/previous-files.tar.gz" -T "$backup/existing-files.txt"
for service in backend frontend; do
  docker tag "$(docker inspect -f '{{.Image}}' "harness-$service")" "harness-$service:rollback-$release"
done
docker exec harness-backend python -m app.maintenance_cli begin "$release"
maintenance=1
changed=1
while IFS= read -r path; do
  mkdir -p "$(dirname "$path")"
  cp "$stage/$path" "$path"
done < "$work/paths.txt"
for service in backend frontend; do
  docker tag "harness-$service:security-$release" "harness-$service:latest"
done
"${compose[@]}" up -d --no-deps --no-build --force-recreate backend
wait_for 45 docker exec harness-backend python -c 'from urllib.request import urlopen;urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2)'
"${compose[@]}" up -d --no-deps --no-build --force-recreate frontend
wait_for 30 curl -fsS http://127.0.0.1:8080/api/v1/health
python3 "$work/verify.py" http://127.0.0.1 https://platformharness.ltd http://127.0.0.1:8080 origin "$after_version"
python3 "$work/inspect_release.py" > "$backup/after.json"
python3 - "$backup/before.json" "$backup/after.json" "$profile" <<'PY'
import json, sys
before, after = (json.load(open(path)) for path in sys.argv[1:3])
assert after["access_mode"] == "public"
assert after["harness-frontend"]["ports"] == {
    "443/tcp": [{"HostIp": "0.0.0.0", "HostPort": "443"}],
    "80/tcp": [{"HostIp": "0.0.0.0", "HostPort": "80"}],
    "8081/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8080"}],
}
for name in ("harness-db", "harness-status"):
    assert before[name] == after[name], name
assert before["harness-backend"]["ports"] == after["harness-backend"]["ports"]
for path, digest in before["protected"].items():
    if sys.argv[3] != "hardening" or path not in {"frontend/nginx.conf", "docker-compose.public.yml", "docker-compose.offline.yml"}:
        assert digest == after["protected"][path], path
PY
sha256sum -c --quiet "$work/manifest.sha256"
docker exec harness-backend python -m app.maintenance_cli end "$release"
maintenance=0
changed=0
echo "Release $release complete. Backup: $backup"
