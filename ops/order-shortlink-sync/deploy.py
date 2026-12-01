#!/usr/bin/env python3
"""Run on the authorized host after isolated tests. Not a frontend release."""
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone

BASELINE = "c737f51545887e527163469ec6a35699c62c1136a5e8295897eeb9a1c4e8acae"
ROOT = Path("/srv/subdomain-short")
CRON = Path("/etc/cron.d/harness-order-shortlinks")
HOME = ROOT / "order-sync"
APP = ROOT / "app.py"
PROTECTED = [".env", "frontend/nginx.conf", "docker-compose.prod.yml", "docker-compose.public.yml", "docker-compose.offline.yml"]
HASHES = {"app.py":"5bf3a00772d74e52beea554d402f620229a11e3afb1e0d5c46f6d78bfe7380d1",
          "probe.py":"6ed8e7061fd4f134013e790feb238e9b9f5d5de6c3c3967fe987872ecbd31282",
          "sync.py":"3cf46178f46b329e9bd006ccedb3b86ca8a4e9486b4e8aa50780734882a404da",
          "test_sync.py":"953b817a5b60cbe1756a36cbda04b18d506fbf95c722e4fbf3d74dc2b45cf94a"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def containers():
    names = ["harness-frontend", "harness-backend", "harness-db", "harness-status"]
    return {name: subprocess.check_output(["docker", "inspect", "--format", "{{.Id}}", name], text=True).strip() for name in names}


def get_json(url, host=None):
    request = urllib.request.Request(url, headers={"Host":host} if host else {})
    with urllib.request.urlopen(request, timeout=10) as response:return json.load(response)


def main():
    import os
    os.umask(0o077)
    archive = Path(sys.argv[1]).resolve()
    release = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
    backup = Path("/data/harness/backups") / ("order-shortlink-expiry-" + release)
    stage = Path("/tmp") / ("order-shortlink-expiry-" + release)
    with Path("/data/harness/deploy-maintenance.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert digest(APP) == BASELINE, "short service baseline drifted"
        assert not CRON.exists() and not HOME.exists(), "sync already installed; inspect before updating"
        assert subprocess.check_output(["systemctl", "is-active", "cron"], text=True).strip() == "active"
        assert get_json("http://127.0.0.1:8080/api/v1/health")["version"] == "0.20.1"
        before = containers()
        protected = {name:digest(Path("/app/harness")/name) for name in PROTECTED}
        stage.mkdir(mode=0o700)
        allowed = {"app.py", "probe.py", "sync.py", "test_sync.py"}
        with tarfile.open(archive, "r:gz") as tar:
            assert {m.name for m in tar.getmembers()} == allowed
            for member in tar.getmembers():
                assert member.isfile() and member.name in allowed
                (stage/member.name).write_bytes(tar.extractfile(member).read())
                assert digest(stage/member.name) == HASHES[member.name], "candidate differs from tested source"
                compile((stage/member.name).read_text(), str(stage/member.name), "exec")
        backup.mkdir(mode=0o700)
        shutil.copy2(APP, backup/"app.py.before")
        source = sqlite3.connect(str(ROOT/"links.db"))
        snapshot = sqlite3.connect(str(backup/"links.db"))
        try:
            source.backup(snapshot)
            assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            source.close();snapshot.close()
        (backup/"baseline.json").write_text(json.dumps({"containers":before,"protected":protected,"app_sha256":BASELINE}))
        HOME.mkdir(mode=0o700)
        for name in ["sync.py", "probe.py"]:
            shutil.copy2(stage/name, HOME/name);(HOME/name).chmod(0o600)
        changed = False
        cron_created = False
        try:
            preview = json.loads(subprocess.check_output(["/usr/bin/python3", str(HOME/"sync.py"), "--dry-run"], text=True))
            assert preview["ok"] and preview["dry_run"]
            print("Lifecycle preview: " + json.dumps(preview), flush=True)
            # Keep a second baseline check immediately before replacing the service.
            assert digest(APP) == BASELINE
            changed=True;shutil.copy2(stage/"app.py", APP)
            subprocess.run(["docker", "restart", "harness-subdomain-short"], check=True, capture_output=True)
            for _ in range(20):
                try:
                    status = get_json("http://127.0.0.1:8080/api/status", "s.platformharness.ltd")
                    assert "enabled" in status
                    break
                except Exception:time.sleep(.5)
            else:raise RuntimeError("short service did not recover")
            subprocess.run(["/usr/bin/python3", str(HOME/"sync.py")], check=True)
            result = json.loads((HOME/"state.json").read_text());assert result["ok"]
            assert containers() == before
            assert {name:digest(Path("/app/harness")/name) for name in PROTECTED} == protected
            assert not CRON.exists()
            cron_created = True
            CRON.write_text("# Managed order shortlink lifecycle sync; no unrelated cron jobs changed.\n"
                "SHELL=/bin/sh\nPATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n"
                "* * * * * root /usr/bin/python3 /srv/subdomain-short/order-sync/sync.py >> /var/log/harness-order-shortlinks.log 2>&1\n")
            CRON.chmod(0o644)
            metadata = {"release":release,"backup":str(backup),"app_sha256":digest(APP),"sync":result,"shortlink":status}
            (backup/"release.json").write_text(json.dumps(metadata))
            print(json.dumps(metadata), flush=True)
        except Exception:
            if cron_created and CRON.exists():CRON.unlink()
            if changed:
                shutil.copy2(backup/"app.py.before", APP)
                subprocess.run(["docker", "restart", "harness-subdomain-short"], check=True, capture_output=True)
            print("Sync not scheduled; original short service restored when changed. Backup: " + str(backup), flush=True)
            raise


if __name__ == "__main__":
    main()
