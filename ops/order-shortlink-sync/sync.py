#!/usr/bin/env python3
"""Retired lifecycle scheduler. Order validity is enforced by the order system.

Keep target_key for scoped migrations and existing receipt QR tooling.
Running this entry point no longer reads orders or expires short links.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

HOSTS = {"www.platformharness.ltd", "platformharness.ltd"}
PATHS = {"/lookup", "/lookup/confirm", "/orders", "/orders/receipt"}


def target_key(link_id, target):
    try:
        url = urlsplit(target)
        if url.scheme not in ("http", "https") or url.hostname not in HOSTS or url.username or url.password:
            return None
        if url.port not in (None, 80, 443) or url.path.rstrip("/") not in PATHS:
            return None
        fragment = parse_qs(url.fragment, keep_blank_values=True)
        if "access" in fragment and url.path.rstrip("/") in ("/lookup", "/orders"):
            values = fragment["access"]
            # Match URLSearchParams.get: first value. Invalid tokens are invalid links too.
            return {"id": link_id, "kind": "private", "hash": hashlib.sha256(values[0].encode()).hexdigest()}
        value = fragment.get("ref", fragment.get("order", []))
        if not value:
            return None
        number = re.sub(r"[\s\-–—－]+", "", value[0]).upper()
        if len(number) == 10 and not (number.isascii() and number.isdigit()):
            number = number[:5] + "-" + number[5:]
        elif len(number) != 10:
            number = re.sub(r"\s+", "", value[0]).upper()
        kind = "receipt" if url.path.rstrip("/") in ("/lookup/confirm", "/orders/receipt") else "query"
        result = {"id": link_id, "kind": kind, "number": number}
        if kind == "receipt" and "qr" in fragment:
            result["qr_hash"] = hashlib.sha256(fragment["qr"][0].encode()).hexdigest()
        return result
    except (ValueError, UnicodeError):
        return None


def run(db_path=None, probe_path=None, check=None, dry_run=False):
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "ok": True,
            "disabled": True, "policy": "order-system", "checked": 0,
            "invalid": 0, "expired": 0, "dry_run": dry_run}


def main():
    import fcntl  # Host scheduler is Linux; helper functions remain testable on Windows.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="/srv/subdomain-short/links.db")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    home = Path(__file__).resolve().parent
    with (home / "sync.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        os.umask(0o077)
        try:
            result = run(args.db, home / "probe.py", dry_run=args.dry_run)
        except Exception:
            result = {"checked_at": datetime.now(timezone.utc).isoformat(), "ok": False, "error": "retired scheduler status update failed"}
        tmp = home / "state.tmp"
        tmp.write_text(json.dumps(result) + "\n")
        tmp.replace(home / "state.json")
        if not result["ok"] or result.get("expired") or args.dry_run:
            print(json.dumps(result), flush=True)
        if not result["ok"]:
            sys.exit(1)


if __name__ == "__main__":
    main()
