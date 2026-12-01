#!/usr/bin/env bash
# Wrap an existing deployment command. Does not change nginx/compose/filing access.
# Example: bash ops/deploy-with-maintenance.sh 20261021-160000 -- bash /tmp/deploy-release.sh ...
set -Eeuo pipefail
release="${1:?release timestamp required}"; shift
[[ "$release" =~ ^[0-9]{8}-[0-9]{6}$ ]] || exit 2
[[ "${1:-}" == -- ]] && shift
(( $# > 0 )) || { echo 'A deployment command is required'; exit 2; }
exec 9>/data/harness/deploy-maintenance.lock
flock -n 9 || { echo 'Another managed deployment is running'; exit 1; }
docker exec harness-backend python -m app.maintenance_cli begin "$release"
finish(){
  result=$?; trap - EXIT
  # Only the deployment command knows whether its asset and migration checks passed.
  if (( result == 0 )) && curl --max-time 8 -fsS http://127.0.0.1:8080/api/v1/health >/dev/null; then
    if ! docker exec harness-backend python -m app.maintenance_cli end "$release"; then
      echo 'Could not close deployment maintenance; owner review required'; result=1
    fi
  else
    echo 'Deployment failed or site health is unconfirmed; maintenance remains enabled for owner review'; result=1
  fi
  exit "$result"
}
trap finish EXIT
"$@"
