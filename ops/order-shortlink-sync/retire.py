#!/usr/bin/env python3
"""Scoped host release: permanent order redirects, no order authorization changes.

Usage on host: python3 retire.py <tested-sync.py> <sha256>
Backup SQLite and exact changed rows stay root-only on the host.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo


def load_sync(path):
    spec = importlib.util.spec_from_file_location("retired_order_sync", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def select_updates(conn, target_key):
    return [dict(row) for row in conn.execute("SELECT id,target,expires_at FROM links WHERE expires_at IS NOT NULL")
            if target_key(row["id"], row["target"])]


def make_permanent(conn, rows):
    count = 0
    with conn:
        for row in rows:
            count += conn.execute("UPDATE links SET expires_at=NULL WHERE id=? AND target=? AND expires_at=?",
                                  (row["id"], row["target"], row["expires_at"])).rowcount
    return count


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    import fcntl
    os.umask(0o077)
    candidate = Path(sys.argv[1]).resolve()
    assert digest(candidate) == sys.argv[2], "candidate hash changed"
    module = load_sync(candidate)
    assert module.run(None, None)["disabled"] is True
    root = Path("/srv/subdomain-short")
    home = root / "order-sync"
    cron = Path("/etc/cron.d/harness-order-shortlinks")
    release = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d-%H%M%S")
    backup = Path("/data/harness/backups") / ("order-shortlink-permanent-" + release)
    with Path("/data/harness/deploy-maintenance.lock").open("a") as publish_lock:
        fcntl.flock(publish_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (home / "sync.lock").open("a") as sync_lock:
            fcntl.flock(sync_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert digest(home / "sync.py") == "f2d4b7583931a0b6387c502c0b820e7bbe13dbd0c80e9d1be5ce0ea32d7cc938", "sync baseline changed"
            assert digest(cron) == "0ad2096ce557c8f4bdf94004d44c282cdd8f53dcf05918c013e7a539485e0d99", "cron baseline changed"
            protected = [root / "app.py", home / "probe.py", Path("/etc/cron.d/harness-subdomain-visits"),
                         Path("/app/harness/frontend/nginx.conf"), Path("/app/harness/docker-compose.prod.yml")]
            before = {str(path): digest(path) for path in protected}
            names = ["harness-frontend", "harness-backend", "harness-db", "harness-status", "harness-subdomain-short"]
            containers = subprocess.check_output(["docker", "inspect", "--format", "{{.Id}}", *names], text=True)
            backup.mkdir(mode=0o700)
            shutil.copy2(home / "sync.py", backup / "sync.py.before")
            shutil.copy2(cron, backup / "cron.before")
            with closing(sqlite3.connect(str(root / "links.db"), timeout=10)) as conn:
                conn.row_factory = sqlite3.Row
                with closing(sqlite3.connect(str(backup / "links.sqlite"))) as snapshot:
                    conn.backup(snapshot)
                    assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                rows = select_updates(conn, module.target_key)
                (backup / "changed-rows.json").write_text(json.dumps(rows), encoding="utf-8")
                # Disable future invocations before making any link permanent.
                cron.unlink()
                pending = home / "sync.py.pending"
                shutil.copy2(candidate, pending)
                pending.chmod(0o600)
                pending.replace(home / "sync.py")
                deployed = Path("/app/harness/ops/order-shortlink-sync")
                deployed.mkdir(parents=True, exist_ok=True)
                shutil.copy2(home / "sync.py", deployed / "sync.py")
                count = make_permanent(conn, rows)
                assert count == len(rows), "concurrent target change; inspect backup, scheduler stays retired"
                assert not select_updates(conn, module.target_key), "order links still have expiration"
                assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            # main writes the retired status under its own lock after this block.
        subprocess.run(["/usr/bin/python3", str(home / "sync.py")], check=True, capture_output=True)
        state = json.loads((home / "state.json").read_text())
        assert state["ok"] and state["disabled"]
        assert not cron.exists()
        assert {str(path): digest(path) for path in protected} == before
        assert subprocess.check_output(["docker", "inspect", "--format", "{{.Id}}", *names], text=True) == containers
        with urllib.request.urlopen("http://127.0.0.1:8080/api/v1/health", timeout=10) as response:
            health = json.load(response)
        result = {"release": release, "backup": str(backup), "restored": count,
                  "cron_removed": True, "scheduler_disabled": True, "sync_sha256": digest(home / "sync.py"),
                  "protected_unchanged": True, "containers_unchanged": True, "backend_version": health.get("version")}
        (backup / "release.json").write_text(json.dumps(result))
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
