#!/usr/bin/env python3
"""小统计服务：为 test.platformharness.ltd 记录真实的浏览量 / 访问数 / 游客数。

- 只统计带 JS 标记（vid）的页面访问，爬虫与无 JS 请求不计入。
- vid 由浏览器本地生成并保存在 localStorage，服务端只保存随机串。
- **不保存 IP、不保存 UA、不写 cookie**；IP 仅用于限流判断且不落盘。
- 数据落在 /data/stats.json（宿主机 /srv/subdomain-stats/stats.json），容器重建不丢。
"""
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA_DIR = os.environ.get("STATS_DATA", "/data")
DATA_FILE = os.path.join(DATA_DIR, "stats.json")
PORT = int(os.environ.get("STATS_PORT", "8080"))
SESSION_GAP = 30 * 60          # 30 分钟内同一访客算同一次访问
PRUNE_AFTER = 45 * 24 * 3600   # 45 天没出现的访客从索引里清掉（不影响累计游客数）
MAX_SEEN = 20000
VID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")

_lock = threading.Lock()


def _load():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return {
            "views": int(raw.get("views", 0)),
            "visits": int(raw.get("visits", 0)),
            "visitors": int(raw.get("visitors", 0)),
            "seen": {str(k): int(v) for k, v in dict(raw.get("seen", {})).items()},
        }
    except Exception:
        return {"views": 0, "visits": 0, "visitors": 0, "seen": {}}


_state = _load()


def _save():
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_state, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, DATA_FILE)


def _prune(now):
    seen = _state["seen"]
    stale = [k for k, ts in seen.items() if now - ts > PRUNE_AFTER]
    for k in stale:
        seen.pop(k, None)
    if len(seen) <= MAX_SEEN:
        return
    items = sorted(seen.items(), key=lambda kv: kv[1])
    for k, _ in items[: len(items) - MAX_SEEN]:
        seen.pop(k, None)


def _snapshot(now, counted=True):
    return {
        "views": _state["views"],
        "visits": _state["visits"],
        "visitors": _state["visitors"],
        "updated": int(now),
        "counted": counted,
    }


def record(vid):
    now = int(time.time())
    with _lock:
        _state["views"] += 1
        first = vid not in _state["seen"]
        last = _state["seen"].get(vid, 0)
        if first:
            _state["visitors"] += 1
        if first or now - last > SESSION_GAP:
            _state["visits"] += 1
        _state["seen"][vid] = now
        _prune(now)
        _save()
        return _snapshot(now, True)


class Handler(BaseHTTPRequestHandler):
    server_version = "stats/1.0"
    sys_version = ""

    def log_message(self, fmt, *args):
        # 只记方法 + 路径 + 状态，不记 IP / UA
        try:
            print("[stats] " + (fmt % args), flush=True)
        except Exception:
            pass

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/api/stats", "/api/stats/"):
            with _lock:
                return self._send(200, _snapshot(time.time(), True))
        if path in ("/health", "/healthz"):
            return self._send(200, {"status": "ok"})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/api/stats/hit", "/api/stats/hit/"):
            return self._send(404, {"error": "not found"})
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 1024)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        vid = ""
        try:
            vid = str((json.loads(raw or b"{}") or {}).get("vid") or "")
        except Exception:
            vid = ""
        if not VID_RE.match(vid):
            # 没有合法访客标记（爬虫、脚本、禁用了存储）→ 只回数字，不计数
            with _lock:
                return self._send(200, _snapshot(time.time(), False))
        return self._send(200, record(vid))


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DATA_FILE):
        _save()
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("[stats] listening on 0.0.0.0:%d, data=%s" % (PORT, DATA_FILE), flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
