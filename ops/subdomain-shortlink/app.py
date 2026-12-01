#!/usr/bin/env python3
"""Platform Harness short link service (stdlib only).

Routes
  GET  /                           plain info page (ICP / police record)
  GET  /healthz                    health check
  GET  /api/item/<id>              public metadata JSON
  GET  /<id>                       302 redirect (410 when expired, 404 when unknown)
  POST /api/create                 create a short link (JSON or form-encoded)
  POST /api/create/batch           batch create (<=100 items)
  GET  /admin                      admin list (token protected)
  GET  /admin/item/<id>            admin detail
  GET  /admin/policy               policy page
  GET  /api/admin/list             JSON list (status/q/limit/offset)
  GET  /api/admin/export           JSON export
  GET  /api/admin/settings         JSON policy
  POST /api/admin/delete           delete one or many ({"id":...} or {"ids":[...]})
  POST /api/admin/purge            purge expired links
  POST /api/admin/import           bulk import (<=500)
Storage: SQLite at $SL_DB (default /data/links.db).
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import ipaddress
import sqlite3
import threading
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA_DIR = os.environ.get("SL_DATA_DIR", "/data")
DB_PATH = os.environ.get("SL_DB", os.path.join(DATA_DIR, "links.db"))
TOKEN_PATH = os.environ.get("SL_TOKEN_FILE", os.path.join(DATA_DIR, "admin.token"))
BASE_URL = os.environ.get("SL_BASE_URL", "https://s.platformharness.ltd").rstrip("/")
PORT = int(os.environ.get("SL_PORT", "8080"))
HOST = os.environ.get("SL_HOST", "0.0.0.0")
# 只生成小写字母+数字（去掉易混 i/l/o/0/1），保证 URL 大小写无关、兼容旧短链
ID_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
ID_MIN, ID_MAX = 4, 16
DEFAULT_ID_LEN = int(os.environ.get("SL_ID_LENGTH", "6"))
MAX_TARGET_LEN = int(os.environ.get("SL_MAX_TARGET_LEN", "12000"))
MAX_DATA_LEN = int(os.environ.get("SL_MAX_DATA_LEN", "6000"))
MAX_BODY = 262144
BATCH_LIMIT = 100
IMPORT_LIMIT = 500
RATE_LIMIT = int(os.environ.get("SL_RATE_LIMIT", "60"))
ALLOWED_HOSTS = tuple(h.strip().lower() for h in os.environ.get("SL_ALLOWED_HOSTS", "platformharness.ltd").split(",") if h.strip())
CORS_ORIGINS = tuple(o.strip() for o in os.environ.get("SL_CORS_ORIGINS", "https://test.platformharness.ltd,http://test.platformharness.ltd,https://platformharness.ltd,https://www.platformharness.ltd,https://s.platformharness.ltd").split(",") if o.strip())
COOKIE_NAME = "ph_sl_admin"
PAGE_SIZE = 40
RESERVED = {"admin", "api", "healthz", "robots", "favicon", "static", "assets", "login", "logout", "policy", "item"}
ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
PATH_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
DATE_IN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

local = threading.local()
Settings = dict(default_ttl_days=0, max_ttl_days=3650, retention_days=0, id_length=DEFAULT_ID_LEN, service_enabled=1, external_mode="admin")
_cache = {}
_cache_lock = threading.Lock()
CACHE_MAX = 20000
_rate = {}
_rate_lock = threading.Lock()
_last_purge = [0.0]


def log(msg):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), msg, flush=True)


def base_join(path):
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return BASE_URL + ("" if path.startswith("/") else "/") + path


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def now_dt():
    return datetime.now(timezone.utc)


def human_utc(iso):
    return iso or ""


def human_local(iso):
    if not iso:
        return ""
    try:
        dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return iso
    return (dt + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S") + " +08"


def token():
    try:
        with open(TOKEN_PATH, "r", encoding="utf-8") as fh:
            value = fh.read().strip()
    except FileNotFoundError:
        value = ""
    if not value:
        value = secrets.token_urlsafe(32)
        os.makedirs(os.path.dirname(TOKEN_PATH) or ".", exist_ok=True)
        fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(value + "\n")
    return value


ADMIN_TOKEN = token()
COOKIE_VALUE = hashlib.sha256(ADMIN_TOKEN.encode()).hexdigest()


def db():
    conn = getattr(local, "conn", None)
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=5000")
        local.conn = conn
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS links (
        id TEXT PRIMARY KEY,
        mode TEXT NOT NULL,
        target TEXT NOT NULL,
        base TEXT,
        data TEXT,
        note TEXT,
        created_at TEXT NOT NULL,
        created_ip TEXT,
        user_agent TEXT,
        expires_at TEXT,
        custom INTEGER NOT NULL DEFAULT 0,
        hits INTEGER NOT NULL DEFAULT 0,
        last_hit_at TEXT
    )"""
    )
    # 旧库迁移：先补列，再建依赖新列的索引（顺序不能反，否则老库启动会报 no such column）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(links)").fetchall()]
    for key, col in (("note", "TEXT"), ("expires_at", "TEXT"), ("custom", "INTEGER NOT NULL DEFAULT 0"), ("source", "TEXT"), ("actor", "TEXT"), ("interstitial", "INTEGER NOT NULL DEFAULT 0")):
        if key not in cols:
            conn.execute("ALTER TABLE links ADD COLUMN " + key + " " + col)
            log("migrated column: " + key)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_links_created ON links(created_at DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_links_expires ON links(expires_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_links_target ON links(target)")
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    defaults = {
        "default_ttl_days": os.environ.get("SL_DEFAULT_TTL_DAYS", "0"),
        "max_ttl_days": os.environ.get("SL_MAX_TTL_DAYS", "3650"),
        "retention_days": os.environ.get("SL_RETENTION_DAYS", "0"),
        "id_length": str(DEFAULT_ID_LEN),
        "service_enabled": os.environ.get("SL_SERVICE_ENABLED", "1"),
        "external_mode": os.environ.get("SL_EXTERNAL_MODE", "admin"),
    }
    for key, value in defaults.items():
        if conn.execute("SELECT 1 FROM settings WHERE key=?", [key]).fetchone() is None:
            conn.execute("INSERT INTO settings (key, value) VALUES (?,?)", [key, value])
    load_settings()
    log("db ready: " + DB_PATH)


def load_settings():
    global Settings
    conn = db()
    data = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM settings").fetchall()}
    Settings = dict(
        default_ttl_days=to_int(data.get("default_ttl_days"), 0),
        max_ttl_days=to_int(data.get("max_ttl_days"), 3650),
        retention_days=to_int(data.get("retention_days"), 0),
        id_length=to_int(data.get("id_length"), DEFAULT_ID_LEN),
        service_enabled=to_int(data.get("service_enabled"), 1),
        external_mode=str(data.get("external_mode") or "admin"),
    )
    if Settings.get("external_mode") not in ("off", "admin", "all"):
        Settings["external_mode"] = "admin"
    if Settings["id_length"] < ID_MIN or Settings["id_length"] > ID_MAX:
        Settings["id_length"] = DEFAULT_ID_LEN
    return Settings


def save_settings(values):
    conn = db()
    for key, value in values.items():
        conn.execute("INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", [key, str(value)])
    load_settings()


def to_int(value, fallback):
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def truthy(value):
    return str(value).strip().lower() in ("1", "true", "on", "yes", "enable", "enabled")


def new_id(length=None):
    size = length or Settings["id_length"]
    return "".join(secrets.choice(ID_ALPHABET) for _ in range(size))


def external_allowed(is_admin=False):
    """站外目标策略：off=谁都不行；admin=仅管理员；all=公开接口也可以。"""
    mode = Settings.get("external_mode", "admin")
    if mode == "all":
        return True
    if mode == "admin":
        return bool(is_admin)
    return False


def host_allowed(host):
    if not host:
        return False
    for suffix in ALLOWED_HOSTS:
        suffix = suffix.lstrip(".")
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def check_rate(ip, weight=1):
    ts = time.time()
    with _rate_lock:
        bucket = [t for t in (_rate.get(ip) or []) if ts - t < 60]
        if len(bucket) + weight > RATE_LIMIT:
            _rate[ip] = bucket
            return False
        bucket.extend([ts] * weight)
        _rate[ip] = bucket
        if len(_rate) > 5000:
            for key in list(_rate.keys()):
                if not _rate[key] or ts - _rate[key][-1] > 300:
                    _rate.pop(key, None)
        return True


# ---- 测试页短链生成器：白名单 + 隐藏解锁 ----
POKE_NEED = 5
POKE_WINDOW = 900
UNLOCK_TTL = 1800
_unlock = {}
_unlock_lock = threading.Lock()


def unlock_remaining(ip):
    ts = time.time()
    with _unlock_lock:
        rec = _unlock.get(ip)
        if not rec:
            return 0
        until = rec.get("until") or 0
        if until > ts:
            return int(until - ts)
        if not rec.get("pokes"):
            _unlock.pop(ip, None)
        return 0


def page_poke(ip):
    ts = time.time()
    with _unlock_lock:
        if len(_unlock) > 5000:
            for key in [k for k, v in _unlock.items() if (v.get("until") or 0) < ts and not v.get("pokes")]:
                _unlock.pop(key, None)
        rec = _unlock.get(ip)
        if not rec:
            rec = {"pokes": [], "until": 0}
            _unlock[ip] = rec
        if (rec.get("until") or 0) > ts:
            return {"unlocked": True, "remaining": int(rec["until"] - ts), "pokes": 0}
        rec["pokes"] = [t for t in rec.get("pokes", []) if ts - t < POKE_WINDOW]
        rec["pokes"].append(ts)
        left = POKE_NEED - len(rec["pokes"])
        if left <= 0:
            rec["pokes"] = []
            rec["until"] = ts + UNLOCK_TTL
            log("page unlock ip=" + ip)
            return {"unlocked": True, "remaining": UNLOCK_TTL, "pokes": 0}
        return {"unlocked": False, "remaining": 0, "pokes": len(rec["pokes"]), "need": left}


# Cloudflare 边缘网段：只有来自这些地址的请求才信任 CF-Connecting-IP，
# 直连源站伪造该头不会生效。
CF_NETWORKS = tuple(ipaddress.ip_network(net) for net in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32",
    "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32",
))


def is_cf_ip(ip):
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return False
    return any(addr in net for net in CF_NETWORKS)


def mask_ip(ip):
    ip = (ip or "").strip()
    if not ip:
        return ""
    if ":" in ip:
        parts = [p for p in ip.split(":") if p]
        return ":".join(parts[:3]) + ":*" if parts else "*"
    parts = ip.split(".")
    if len(parts) == 4:
        return parts[0] + "." + parts[1] + "." + parts[2] + ".*"
    return "*"

def cache_get(link_id):
    with _cache_lock:
        rec = _cache.get(link_id)
        if rec:
            target = urllib.parse.urlsplit(rec["target"])
            if target.hostname in ("platformharness.ltd", "www.platformharness.ltd") and target.path.rstrip("/") in ("/lookup", "/lookup/confirm", "/orders", "/orders/receipt"):
                # The host lifecycle job can expire order links directly in SQLite.
                # Re-read these rows so a cached permanent redirect cannot outlive it.
                return None
        return rec


def cache_put(link_id, target, expires_at=None, interstitial=0):
    with _cache_lock:
        if len(_cache) >= CACHE_MAX:
            for key in list(_cache.keys())[: CACHE_MAX // 10]:
                _cache.pop(key, None)
        _cache[link_id] = {"target": target, "expires_at": expires_at, "interstitial": int(interstitial or 0)}


def cache_drop(link_id):
    with _cache_lock:
        _cache.pop(link_id, None)


def esc(value):
    text = "" if value is None else str(value)
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace('"', "&quot;").replace("'", "&#39;"))


BASE_CSS = """body{margin:0;background:#fff;color:#111;font:15px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:760px;margin:0 auto;padding:56px 22px 40px}
h1{font-size:22px;margin:0 0 6px}h2{font-size:15px;margin:26px 0 8px}p{margin:0 0 12px;color:#333}
code{background:#f3f3f3;padding:1px 5px;border-radius:4px;font-size:13px}
footer{margin-top:34px;padding-top:16px;border-top:1px solid #e5e5e5;font-size:13px;color:#555}
footer p{margin:4px 0;color:#555}footer a{color:#0a58ca;text-decoration:none}
.muted{color:#777;font-size:13px}table{border-collapse:collapse;font-size:13px}
td,th{padding:4px 10px 4px 0;text-align:left;vertical-align:top}"""


def service_enabled():
    return bool(Settings.get("service_enabled", 1))


def status_text():
    return "运行中 (Running)" if service_enabled() else "已停用 (Disabled)"


def info_html():
    state = status_text()
    tone = "#18794e" if service_enabled() else "#b42318"
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Platform Harness · Shortlink Service</title>
<style>body{margin:0;background:#fff;color:#111;font:15px/1.85 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:640px;margin:0 auto;padding:88px 24px 48px}
h1{font-size:20px;font-weight:600;letter-spacing:.2px;margin:0 0 26px}
p{margin:0 0 14px;color:#333}
.state b{color:""" + tone + """}
footer{margin-top:56px;padding-top:18px;border-top:1px solid #ececec;font-size:13px;color:#666;line-height:2}
footer a{color:#666;text-decoration:none}footer a:hover{text-decoration:underline}
</style></head>
<body><main>
<h1>Platform Harness · Shortlink Service</h1>
<p>本服务仅用于 platformharness.ltd 站内长链接压缩、短链跳转与二维码生成。</p>
<p class="state">API 状态：<b>""" + state + """</b></p>
<p>隐私声明：本服务严格遵循零收集原则，仅统计短链访问频次与时间，绝不记录访客隐私。</p>
<footer>
<p>© 2026 <a href="/admin" title="管理入口" style="color:inherit;text-decoration:none;cursor:default" rel="nofollow">Platform Harness.</a></p>
<p><a href="https://beian.miit.gov.cn/" rel="noopener" target="_blank">苏ICP备2026082466号-1</a></p>
<p><a href="https://beian.mps.gov.cn/#/query/webSearch?code=32011502014467" rel="noreferrer" target="_blank"><img src="https://platformharness.ltd/record-icons/police.png" alt="" width="16" height="16" style="vertical-align:-3px;margin-right:5px">苏公网安备32011502014467号</a></p>
</footer>
</main></body></html>"""

def message_page(title, text, status_note=""):
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>""" + esc(title) + """</title><style>""" + BASE_CSS + """</style></head><body><main>
<h1>""" + esc(title) + """</h1><p>""" + text + """</p>
""" + (('<p class="muted">' + esc(status_note) + "</p>") if status_note else "") + """
<p class="muted"><a href="/">返回说明页</a></p>
</main></body></html>"""


SAFETY_CSS = """*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:16px;background:#eef2f7;color:#0f172a;font:15px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
.card{box-sizing:border-box;width:100%;max-width:560px;background:#fff;border:1px solid #e2e8f0;border-radius:16px;box-shadow:0 18px 50px -22px rgba(15,23,42,.35);padding:28px 26px 24px}
.badge{display:inline-flex;align-items:center;gap:8px;padding:4px 10px;border-radius:999px;background:#fff7ed;color:#b45309;font-size:12px;font-weight:600;letter-spacing:.02em}
.badge i{display:inline-block;width:15px;height:15px;border-radius:50%;background:#f59e0b;color:#fff;font-style:normal;font-size:11px;line-height:15px;text-align:center;font-weight:700}
h1{margin:14px 0 6px;font-size:21px;letter-spacing:-.01em}
.lead{margin:0 0 18px;color:#475569;font-size:14px}
.url{border:1px solid #e2e8f0;background:#f8fafc;border-radius:10px;padding:12px 14px;margin-bottom:16px}
.url .host{font-weight:700;color:#0e7490;font-size:15px;overflow-wrap:anywhere}
.url .rest{margin-top:3px;color:#64748b;font-size:12px;font-family:ui-monospace,Consolas,monospace;overflow-wrap:anywhere;word-break:break-word;max-height:64px;overflow:auto}
ul{margin:0 0 20px;padding-left:18px;color:#475569;font-size:13.5px}
ul li{margin:5px 0}
.actions{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.btn{display:inline-block;padding:10px 18px;border-radius:10px;border:1px solid #cbd5e1;background:#fff;color:#334155;text-decoration:none;font-size:14px}
.btn-primary{background:#0e7490;border-color:#0e7490;color:#fff;font-weight:600}
.btn-primary:hover{background:#0b5f76}
.btn:hover{background:#f1f5f9}
.btn-primary:hover{color:#fff}
.count{margin-left:2px;color:#94a3b8;font-size:12.5px}
@media (max-width:480px){body{padding:12px}.card{padding:22px 18px 20px;border-radius:14px}h1{font-size:19px}.lead{font-size:13.5px}ul{font-size:13px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}"""


def safety_page(link_id, target):
    host, path = target_parts(target)
    shown = target if len(target) <= 480 else target[:480] + "…"
    cont = base_join("/" + urllib.parse.quote(link_id) + "?go=1")
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>安全提示 · 即将前往 """ + esc(host) + """</title><style>""" + SAFETY_CSS + """</style></head>
<body><main class="card">
<span class="badge"><i>!</i>安全提示</span>
<h1>您即将前往站外地址</h1>
<p class="lead">这条短链会把你带到下面的网址。请先确认域名是否可信，再决定是否继续。</p>
<div class="url"><div class="host">""" + esc(host) + """</div><div class="rest">""" + esc(shown) + """</div></div>
<ul>
<li>确认上面的域名是你认识的站点，留意拼写相近的仿冒域名。</li>
<li>不要在陌生页面输入账号、密码、验证码或支付信息。</li>
<li>本提示页不会收集你的任何输入，继续后由目标站点负责其内容。</li>
</ul>
<div class="actions">
<a class="btn btn-primary" id="go" href=\"""" + esc(cont) + """\" rel="noreferrer">继续前往</a>
<a class="btn" href="https://platformharness.ltd">取消，返回主站</a>
<span class="count" id="count"></span>
</div>
<noscript><p class="count" style="margin-top:14px">当前浏览器未启用脚本，请点击「继续前往」。</p></noscript>
<script>
(function () {
  var left = 6, el = document.getElementById("count"), go = document.getElementById("go");
  var tick = function () {
    if (!el) return;
    el.textContent = left > 0 ? left + " 秒后自动继续" : "正在跳转…";
    if (left <= 0) { window.location.replace(go.href); return; }
    left -= 1;
    setTimeout(tick, 1000);
  };
  tick();
})();
</script>
</main></body></html>"""


def parse_expiry(spec):
    """Return ISO UTC string or None (never expires)."""
    max_days = Settings["max_ttl_days"]
    now = now_dt()
    raw_at = spec.get("expires_at")
    raw_in = spec.get("expires_in", spec.get("ttl"))
    if raw_at not in (None, ""):
        text = str(raw_at).strip()
        if DATE_IN.match(text):
            text = text + "T23:59:59Z"
        text = text.replace(" ", "T")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            raise ValueError("expires_at 必须是 ISO8601 时间，例如 2026-11-30T12:00:00Z 或 2026-11-30")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        if dt <= now:
            raise ValueError("expires_at 必须晚于当前时间")
        if max_days and dt > now + timedelta(days=max_days):
            raise ValueError("expires_at 超过最大有效期 " + str(max_days) + " 天")
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    if raw_in not in (None, ""):
        text = str(raw_in).strip().lower()
        if text in ("never", "0", "none", "永久"):
            return None
        match = re.fullmatch(r"(\d+)\s*([smhdw]?)", text)
        if not match:
            raise ValueError("expires_in 支持秒数或 30m/12h/7d/2w/never")
        amount = int(match.group(1))
        unit = match.group(2) or "s"
        seconds = amount * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]
        if seconds <= 0:
            return None
        if max_days and seconds > max_days * 86400:
            raise ValueError("expires_in 超过最大有效期 " + str(max_days) + " 天")
        return (now + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
    default_days = Settings["default_ttl_days"]
    if default_days > 0:
        return (now + timedelta(days=default_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def is_expired(row):
    expires = row["expires_at"] if "expires_at" in row.keys() else None
    if not expires:
        return False
    return expires <= now_iso()


def classify(row):
    if is_expired(row):
        return "expired"
    return "active"


def purge_retention():
    days = Settings["retention_days"]
    if days <= 0:
        return
    now = time.time()
    if now - _last_purge[0] < 3600:
        return
    _last_purge[0] = now
    cutoff = (now_dt() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        deleted = db().execute("DELETE FROM links WHERE expires_at IS NOT NULL AND expires_at < ?", [cutoff]).rowcount
        if deleted:
            log("retention purge: " + str(deleted))
    except sqlite3.Error as exc:
        log("retention purge failed: " + str(exc))


def normalize_alias(text):
    alias = str(text).strip().lower()
    if not alias:
        return None
    if not ALIAS_RE.match(alias):
        raise ValueError("alias 只能是 1-32 位字母/数字/下划线/连字符，不能以符号开头")
    if alias in RESERVED:
        raise ValueError("alias 是保留字：" + alias)
    return alias


def build_target(spec, allow_external=False):
    url = spec.get("url") or spec.get("target") or spec.get("dest") or spec.get("long_url")
    base = spec.get("base") or spec.get("page")
    data = spec.get("data", spec.get("json", spec.get("payload")))
    param = str(spec.get("param") or "c")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,15}", param):
        raise ValueError("param 不合法")
    if isinstance(url, str) and url:
        if len(url) > MAX_TARGET_LEN:
            raise ValueError("url 超过 " + str(MAX_TARGET_LEN) + " 字符")
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or (not allow_external and not host_allowed((parts.hostname or "").lower())):
            raise PermissionError("host_not_allowed")
        return "url", url, None, None
    if data is None:
        raise ValueError("需要 url，或 base + data")
    if not isinstance(base, str) or not base:
        raise ValueError("data 模式必须提供 base 页面地址")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme not in ("http", "https") or (not allow_external and not host_allowed((parts.hostname or "").lower())):
        raise PermissionError("host_not_allowed")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_DATA_LEN:
        raise ValueError("data 超过 " + str(MAX_DATA_LEN) + " 字符")
    encoding = str(spec.get("encoding") or "json").strip().lower()
    if encoding in ("json", "urlencode", "raw"):
        encoded = urllib.parse.quote(text, safe="")
    elif encoding == "base64":
        encoded = urllib.parse.quote(base64.b64encode(text.encode("utf-8")).decode("ascii"), safe="")
    elif encoding == "base64url":
        encoded = base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")
    else:
        raise ValueError("encoding 只支持 json / base64 / base64url")
    target = base + ("&" if "?" in base else "?") + param + "=" + encoded
    if len(target) > MAX_TARGET_LEN:
        raise ValueError("最终 URL 超过 " + str(MAX_TARGET_LEN) + " 字符")
    return "data", target, base, text


def create_link(spec, ip, ua, allow_alias=True, source=None, actor="api", allow_external=False):
    mode, target, base, data = build_target(spec, allow_external=allow_external)
    expires_at = parse_expiry(spec)
    alias = normalize_alias(spec.get("alias")) if allow_alias and spec.get("alias") else None
    note = (str(spec.get("note") or "")[:200]) or None
    interstitial = 1 if truthy(spec.get("interstitial")) else 0
    raw_source = source or spec.get("source")
    src_value = None
    if raw_source:
        src_value = str(raw_source).strip()[:40]
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", src_value):
            raise ValueError("source 不合法（只能字母/数字/._-，最长 40）")
    conn = db()
    if alias:
        if conn.execute("SELECT 1 FROM links WHERE id=?", [alias]).fetchone():
            raise ValueError("alias 已被占用：" + alias)
        link_id = alias
        custom = 1
    else:
        link_id = None
        for _ in range(10):
            candidate = new_id(to_int(spec.get("id_length"), None))
            if not conn.execute("SELECT 1 FROM links WHERE id=?", [candidate]).fetchone():
                link_id = candidate
                break
        if not link_id:
            raise RuntimeError("id_collision")
        custom = 0
    created_at = now_iso()
    conn.execute(
        "INSERT INTO links (id, mode, target, base, data, note, created_at, created_ip, user_agent, expires_at, custom, source, actor, interstitial) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [link_id, mode, target, base, data, note, created_at, ip, (ua or "")[:180], expires_at, custom, src_value, actor, interstitial],
    )
    cache_put(link_id, target, expires_at, interstitial)
    purge_retention()
    return {
        "id": link_id,
        "short": BASE_URL + "/" + link_id,
        "target": target,
        "mode": mode,
        "encoding": (str(spec.get("encoding") or "json").strip().lower() if mode == "data" else None),
        "alias": bool(custom),
        "expires_at": expires_at,
        "created_at": created_at,
        "source": src_value,
        "actor": actor,
        "interstitial": bool(interstitial),
    }


def parse_spec(raw, form_mode=False):
    if form_mode:
        text = raw.decode("utf-8", "replace")
        spec = {k: v[0] for k, v in urllib.parse.parse_qs(text, keep_blank_values=True).items()}
        for key in ("data", "json", "payload"):
            if key in spec and isinstance(spec[key], str) and spec[key].strip().startswith(("{", "[")):
                try:
                    spec[key] = json.loads(spec[key])
                except ValueError:
                    pass
        return spec
    spec = json.loads(raw.decode("utf-8"))
    if not isinstance(spec, dict):
        raise ValueError("invalid_body")
    return spec


INFO_CSS = BASE_CSS

ADMIN_CSS = """:root{--bg:#f5f7fa;--panel:#fff;--line:#e6e9ef;--txt:#0f172a;--muted:#64748b;--accent:#0e7490;--accent-soft:#e6f6fa;--ok:#15803d;--ok-bg:#e8f7ee;--danger:#b91c1c;--danger-bg:#fdeaea;--radius:12px;--shadow:0 1px 2px rgba(15,23,42,.04),0 10px 28px -14px rgba(15,23,42,.18)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.topbar{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.9);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.topbar-in{max-width:1280px;margin:0 auto;padding:10px 20px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.brand{font-weight:700;color:var(--txt);letter-spacing:.2px;text-decoration:none;display:flex;align-items:center;gap:8px}
.brand:hover{text-decoration:none}.brand i{width:9px;height:9px;border-radius:3px;background:var(--accent);display:inline-block}
.brand small{color:var(--muted);font-weight:500;font-size:12px}
.nav{display:flex;gap:2px;flex-wrap:wrap;margin-left:auto}
.nav a{padding:6px 11px;border-radius:9px;color:var(--muted);font-size:13px}
.nav a:hover{background:#eef2f7;color:var(--txt);text-decoration:none}
.nav a.active{background:var(--accent-soft);color:var(--accent);font-weight:600}
main{max-width:1280px;margin:0 auto;padding:24px 20px 56px}
h1.page,h1{font-size:21px;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--muted);font-size:13px;margin:0 0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:12px;margin:0 0 18px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:13px 15px;box-shadow:var(--shadow)}
.card b{display:block;font-size:22px;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1.25}
.card span{color:var(--muted);font-size:12px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:16px 18px;box-shadow:var(--shadow);margin:0 0 18px}
.panel h2{font-size:14px;margin:0 0 12px;color:#1e293b}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:0}
input,select,textarea{font:inherit;color:inherit;background:#fff;border:1px solid #d7dee8;border-radius:9px;padding:8px 11px;font-size:13.5px;outline:none;transition:border-color .15s,box-shadow .15s;max-width:100%}
input:focus,select:focus,textarea:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(14,116,144,.13)}
input[type=search]{min-width:250px;flex:1}input[type=checkbox]{width:auto;padding:0;margin:0 6px 0 0}
button,.btn{font:inherit;border:1px solid #d7dee8;background:#fff;color:var(--txt);padding:8px 14px;border-radius:9px;cursor:pointer;font-size:13.5px;text-decoration:none;display:inline-flex;align-items:center;gap:6px;line-height:1.2}
button:hover,.btn:hover{background:#f1f5f9;text-decoration:none}
.btn-primary{background:var(--accent);border-color:var(--accent);color:#fff}.btn-primary:hover{background:#0b5f75}
.btn-danger{color:var(--danger);border-color:#f0c4c4;background:#fff}.btn-danger:hover{background:var(--danger-bg)}
.btn-sm{padding:6px 11px;font-size:12.5px}
.table-wrap{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);overflow:auto;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse;font-size:13px}
thead th{background:#f8fafc;color:var(--muted);font-weight:600;text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap;font-size:12px}
tbody td{padding:10px 12px;border-bottom:1px solid #f1f4f8;vertical-align:top}
tbody tr:hover{background:#fafcff}tbody tr:last-child td{border-bottom:none}
td.num{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums;color:#334155}
td.tgt{max-width:540px;word-break:break-all;color:#334155}
.mono,code,pre{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.id-pill{display:inline-block;padding:2px 9px;border-radius:999px;background:#eef2f7;color:#0f172a;font-family:ui-monospace,Consolas,monospace;font-size:12px;text-decoration:none}
.id-pill:hover{background:#e2e8f0;text-decoration:none}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11.5px;font-weight:600}
.badge.a{background:var(--ok-bg);color:var(--ok)}.badge.e{background:var(--danger-bg);color:var(--danger)}
.muted{color:var(--muted)}
.meta{color:var(--muted);font-size:12.5px;margin:14px 0 0;display:flex;gap:12px;flex-wrap:wrap;align-items:center}.meta a{color:var(--accent)}
form.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:6px 20px}
label{display:block;font-size:13px;color:#334155;margin:0 0 14px}
label>.lbl{display:block;font-weight:600;margin:0 0 6px;color:#1e293b}
label input,label select,label textarea{width:100%;margin-top:2px}
.field{display:block;font-size:13px;color:#334155;margin:0 0 14px}
.field>.lbl{display:block;font-weight:600;margin:0 0 6px;color:#1e293b}
.expiry-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.expiry-row>select{width:auto;min-width:140px;margin:0}
.expiry-custom{display:none;align-items:center;gap:8px}
.expiry-custom.show{display:flex}
.expiry-custom input[type=number]{width:92px;margin:0}
.expiry-custom select{width:auto;min-width:88px;margin:0}
.expiry-row .muted{font-size:12.5px}
.span2{grid-column:1/-1}
.form-actions{display:flex;gap:10px;align-items:center;margin-top:4px;flex-wrap:wrap}
pre{background:#f8fafc;border:1px solid var(--line);border-radius:10px;padding:12px;white-space:pre-wrap;word-break:break-all;font-size:12px;max-height:320px;overflow:auto;margin:0}
.kv{width:100%;border-collapse:collapse;font-size:13px}
.kv th{width:170px;text-align:left;color:var(--muted);font-weight:600;padding:9px 12px 9px 0;border-bottom:1px solid #f1f4f8;vertical-align:top;white-space:nowrap}
.kv td{padding:9px 12px 9px 0;border-bottom:1px solid #f1f4f8;word-break:break-all}
.alert{background:var(--danger-bg);color:var(--danger);border:1px solid #f3c9c9;border-radius:10px;padding:10px 13px;font-size:13px;margin:0 0 14px}
.hero{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.state-dot{width:12px;height:12px;border-radius:50%;display:inline-block;margin-right:8px}
.empty{padding:34px;text-align:center;color:var(--muted);font-size:13px}
.badge{white-space:nowrap}thead th{vertical-align:middle}tbody td{vertical-align:middle}td.tgt{max-width:540px}.kv td pre{white-space:pre-wrap}
.search{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:0 0 16px}
.search input[type=search]{min-width:250px;flex:1}
.search select{min-width:132px}
.table-wrap{margin:0 0 16px}
table.list{width:100%;border-collapse:collapse;font-size:13px;table-layout:fixed}
table.list thead th{background:#f8fafc;color:var(--muted);font-weight:600;font-size:11.5px;letter-spacing:.03em;text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
table.list tbody td{padding:10px 12px;border-bottom:1px solid #f1f4f8;white-space:nowrap;vertical-align:middle;font-size:13px}
table.list tbody tr:nth-child(even){background:#fbfcfe}
table.list tbody tr:hover{background:#f2f8fc}
table.list tbody tr:last-child td{border-bottom:none}
table.list th:nth-child(1),table.list td:nth-child(1){width:8%}
table.list th:nth-child(2),table.list td:nth-child(2){width:7%}
table.list th:nth-child(3),table.list td:nth-child(3){width:10%}
table.list th:nth-child(4),table.list td:nth-child(4){width:11%}
table.list th:nth-child(5),table.list td:nth-child(5){width:28%}
table.list th:nth-child(6),table.list td:nth-child(6){width:12%}
table.list th:nth-child(7),table.list td:nth-child(7){width:9%}
table.list th:nth-child(8),table.list td:nth-child(8){width:5%}
table.list th:nth-child(9),table.list td:nth-child(9){width:10%}
table.list tbody td{overflow:hidden;text-overflow:ellipsis}
table.list td.tgt{max-width:100%}
table.list td.tgt .h{display:block;font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:#64748b;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
table.list td.tgt .u{display:block;color:#1e293b;font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}
table.list td.src{max-width:100%}
table.list td.src span{display:block;overflow:hidden;text-overflow:ellipsis;color:#475569;font-size:12.5px}
table.list td.time{font-variant-numeric:tabular-nums;color:#334155;font-size:12.5px;line-height:1.35}
table.list td.time small{display:block;color:#94a3b8;font-size:11px}
table.list td.num{text-align:right;font-variant-numeric:tabular-nums;color:#334155}
table.list td .muted{color:#94a3b8}
table.list td.src b{font-weight:600;color:#94a3b8;font-size:11px;margin-right:5px;letter-spacing:.02em}
table.list th.th-num{text-align:right}
.kind{font-size:12.5px;color:#334155}
.kind em{margin-left:6px;padding:1px 7px;border-radius:999px;background:#eef2f7;color:#475569;font-size:11px;font-style:normal}
.kind em.safe{background:#e0f2fe;color:#0369a1}
.badge.a::before,.badge.e::before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:currentColor;margin-right:5px;vertical-align:1px}
@media (max-width:760px){main{padding:18px 14px 40px}.nav{margin-left:0;flex-wrap:nowrap;overflow-x:auto;padding-bottom:2px}.nav a{flex:0 0 auto;white-space:nowrap}input[type=search]{min-width:0;width:100%}.kv th{width:92px}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}table.list,table.list tbody{display:block;width:100%}table.list thead{display:none}table.list tbody tr{position:relative;display:block;padding:11px 12px 12px;border-bottom:1px solid #f1f4f8}table.list tbody td{display:block;border:none;padding:0;white-space:normal;width:auto!important}table.list th:nth-child(3),table.list td:nth-child(3),table.list th:nth-child(4),table.list td:nth-child(4),table.list th:nth-child(7),table.list td:nth-child(7),table.list th:nth-child(9),table.list td:nth-child(9){display:none}table.list td:nth-child(1){display:inline-block;margin-right:8px}table.list td:nth-child(2){position:absolute;top:11px;right:12px}table.list td:nth-child(5){margin-top:7px}table.list td:nth-child(5) .h,table.list td:nth-child(5) .u{max-width:100%}table.list td:nth-child(6){margin-top:5px;font-size:11.5px;color:#94a3b8}table.list td:nth-child(6) small{display:inline;margin-left:8px}table.list td:nth-child(8){position:absolute;right:12px;bottom:11px;font-size:12px;color:#64748b}table.list td:nth-child(8)::before{content:"访问 "}}"""

ADMIN_NAV = [("/admin", "短链列表"), ("/admin/new", "新建 / 二维码"), ("/admin/policy", "策略"), ("/admin/power", "启停"), ("/api/admin/export", "导出 JSON"), ("/admin/logout", "退出")]


def admin_header(active=""):
    links = "".join('<a href="' + href + '"' + (' class="active"' if href == active else "") + ">" + label + "</a>" for href, label in ADMIN_NAV)
    return ('<header class="topbar"><div class="topbar-in"><a class="brand" href="/admin"><i></i>Platform Harness <small>Shortlink Admin</small></a>'
            '<nav class="nav">' + links + "</nav></div></header>")


def badge(row):
    return '<span class="badge a">有效</span>' if classify(row) == "active" else '<span class="badge e">已过期</span>'


def short_local(iso):
    if not iso:
        return ""
    try:
        dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) + timedelta(hours=8)
    except ValueError:
        return iso
    return dt.strftime("%m-%d %H:%M")


def short_utc(iso):
    if not iso:
        return ""
    try:
        dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return iso
    return dt.strftime("%m-%d %H:%M")


def rel_time(iso):
    if not iso:
        return ""
    try:
        dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return iso
    delta = (datetime.now(timezone.utc) - dt).total_seconds()
    if delta < 60:
        return "刚刚"
    if delta < 3600:
        return str(int(delta // 60)) + " 分钟前"
    if delta < 86400:
        return str(int(delta // 3600)) + " 小时前"
    if delta < 2592000:
        return str(int(delta // 86400)) + " 天前"
    return short_local(iso)


def src_parts(label):
    label = (label or "").strip()
    for prefix in ("IP", "服务"):
        if label.startswith(prefix):
            rest = label[len(prefix):].lstrip(":： ").strip()
            return prefix, rest or "-"
    return "来源", label or "-"


def target_parts(target):
    rest = target or ""
    for scheme in ("https://", "http://"):
        if rest.startswith(scheme):
            rest = rest[len(scheme):]
            break
    host, sep, path = rest.partition("/")
    path = ("/" + path) if sep else "/"
    return host, path


def admin_page(rows, total, page, params, stats):
    head = "".join([
        "<tr><th>短 ID</th><th>状态</th><th>类型</th><th>来源</th><th>目标地址</th>",
        "<th>创建 (+08)</th><th>过期</th><th class=\"th-num\">访问</th><th>最近访问</th></tr>",
    ])
    body_rows = []
    for row in rows:
        tid = row["id"]
        target = row["target"]
        host, path = target_parts(target)
        kind = esc(row["mode"]) + ("<em>别名</em>" if row["custom"] else "") + ("<em class=\"safe\">提示</em>" if row["interstitial"] else "")
        src = esc(origin_label(row))
        last = row["last_hit_at"]
        body_rows.append(
            "<tr><td><a class=\"id-pill\" href=\"/admin/item/" + esc(tid) + "\">" + esc(tid) + "</a></td>"
            "<td>" + badge(row) + "</td>"
            "<td><span class=\"kind\">" + kind + "</span></td>"
            "<td class=\"src\"><span title=\"" + src + "\"><b>" + esc(src_parts(origin_label(row))[0]) + "</b>" + esc(src_parts(origin_label(row))[1]) + "</span></td>"
            "<td class=\"tgt\"><span class=\"h\" title=\"" + esc(target) + "\">" + esc(host) + "</span>"
            "<span class=\"u\" title=\"" + esc(target) + "\">" + esc(path) + "</span></td>"
            "<td class=\"time\">" + esc(short_local(row["created_at"])) + "<small>UTC " + esc(short_utc(row["created_at"])) + "</small></td>"
            "<td class=\"time\">" + (esc(short_local(row["expires_at"])) if row["expires_at"] else "<span class=\"muted\">永久</span>") + "</td>"
            "<td class=\"num\">" + esc(row["hits"]) + "</td>"
            "<td class=\"time\">" + (esc(rel_time(last)) + "<small>" + esc(short_local(last)) + "</small>" if last else "<span class=\"muted\">-</span>") + "</td></tr>"
        )
    body = "".join(body_rows) or "<tr><td colspan=\"9\" class=\"empty\">暂无记录</td></tr>"
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    q = params.get("q", "")
    status = params.get("status", "all")
    keep = ("&q=" + urllib.parse.quote(q) if q else "") + ("&status=" + urllib.parse.quote(status) if status != "all" else "")
    nav = []
    if page > 1:
        nav.append("<a href=\"/admin?page=" + str(page - 1) + keep + "\">上一页</a>")
    nav.append("第 " + str(page) + " / " + str(pages) + " 页 · 共 " + str(total) + " 条")
    if page < pages:
        nav.append("<a href=\"/admin?page=" + str(page + 1) + keep + "\">下一页</a>")
    cards = "".join([
        '<div class="card"><b>' + str(stats["total"]) + '</b><span>全部短链</span></div>',
        '<div class="card"><b>' + str(stats["active"]) + '</b><span>有效</span></div>',
        '<div class="card"><b>' + str(stats["expired"]) + '</b><span>已过期</span></div>',
        '<div class="card"><b>' + str(stats["aliases"]) + '</b><span>自定义别名</span></div>',
        '<div class="card"><b>' + str(stats["hits"]) + '</b><span>累计访问</span></div>',
        '<div class="card"><b>' + str(Settings["id_length"]) + '</b><span>默认 ID 长度</span></div>',
    ])
    flash = ""
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>短链管理 · Platform Harness</title>
<style>""" + ADMIN_CSS + """</style></head>
<body>""" + admin_header("/admin") + """<main>
<h1>短链管理</h1>
""" + flash + """
<p class="sub">共 """ + str(total) + """ 条记录 · 服务状态：""" + ("运行中 (Running)" if service_enabled() else "已停用 (Disabled)") + """</p>
<div class="panel"><div class="toolbar">
<a class="btn btn-primary" href="/admin/new">＋ 新建短链</a>
<a class="btn" href="/admin/policy">策略</a>
<a class="btn" href="/admin/power">""" + ("停用服务" if service_enabled() else "启用服务") + """</a>
<a class="btn" href="/api/admin/export">导出 JSON</a>
<a class="btn" href="/admin/logout">退出</a>
</div></div>
<div class="cards">""" + cards + """</div>
<form class="search" method="get" action="/admin">
<input type="search" name="q" value=\"""" + esc(q) + """\" placeholder="按短 ID / 目标地址 / 备注搜索">
<select name="status">
<option value="all\"""" + (" selected" if status == "all" else "") + """>全部状态</option>
<option value="active\"""" + (" selected" if status == "active" else "") + """>只看有效</option>
<option value="expired\"""" + (" selected" if status == "expired" else "") + """>只看已过期</option>
</select>
<button type="submit">搜索</button>
</form>
<div class="table-wrap"><table class="list"><thead>""" + head + """</thead><tbody>""" + body + """</tbody></table></div>
<p class="meta">""" + " · ".join(nav) + """</p>
<h2>批量操作</h2>
<div class="panel">
<p>清理：删除所有已过期记录；导入：把 JSON 数组（元素同 <code>/api/create</code> 请求体）一次性导入，最多 500 条。</p>
<form method="post" action="/api/admin/purge" style="display:inline">
<input type="hidden" name="expired" value="1"><input type="hidden" name="redirect" value="/admin">
<button type="submit">删除全部已过期</button>
</form>
<form method="post" action="/admin/import" style="margin-top:12px">
<textarea name="items" rows="5" cols="70" placeholder='[{"url":"https://test.platformharness.ltd/x","alias":"my-link","expires_in":"7d"}]'></textarea><br>
<button type="submit">批量导入 JSON</button>
</form>
</div>
</main></body></html>"""


def external_mode_select():
    mode = Settings.get("external_mode", "admin")
    options = [
        ("off", "禁止（只允许 platformharness.ltd 及子域）"),
        ("admin", "仅管理员可建站外短链（默认，后门开）"),
        ("all", "公开接口也允许站外（不推荐，会变成开放重定向）"),
    ]
    return "".join('<option value="' + value + '"' + (" selected" if value == mode else "") + ">" + label + "</option>" for value, label in options)


def policy_page():
    s = Settings
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>策略设置 · 短链管理</title><style>""" + ADMIN_CSS + """</style></head>
<body>""" + admin_header("/admin/policy") + """<main>
<h1>策略设置</h1>
<div class="panel">
<p>这些默认值只影响“本次没显式指定”的请求；单次创建仍可用 <code>expires_in</code> / <code>expires_at</code> 覆盖。0 表示不限制/永不过期。</p>
<form method="post" action="/admin/policy">
<label>默认有效期（天，0=永不过期）<input type="number" name="default_ttl_days" min="0" max="3650" value=\"""" + str(s["default_ttl_days"]) + """\" required></label>
<label>允许的最大有效期（天，0=不限制）<input type="number" name="max_ttl_days" min="0" max="36500" value=\"""" + str(s["max_ttl_days"]) + """\" required></label>
<label>过期后保留天数（天，0=永久保留记录）<input type="number" name="retention_days" min="0" max="36500" value=\"""" + str(s["retention_days"]) + """\" required></label>
<label>站外目标策略：<select name="external_mode">""" + external_mode_select() + """</select></label>
<label>随机短 ID 长度（4-16）<input type="number" name="id_length" min="4" max="16" value=\"""" + str(s["id_length"]) + """\" required></label>
<button class="btn-primary" type="submit">保存策略</button>
</form>
</div>
<p class="meta"><a href="/admin">返回列表</a></p>
</main></body></html>"""


def item_page(row):
    same = db().execute(
        "SELECT id, created_at, expires_at, hits FROM links WHERE target=? AND id<>? ORDER BY created_at ASC, id ASC LIMIT 50",
        [row["target"], row["id"]],
    ).fetchall()
    same_html = ""
    if same:
        same_rows = "".join(
            "<tr><td><a href=\"/admin/item/" + esc(s["id"]) + "\">" + esc(s["id"]) + "</a></td>"
            "<td>" + esc(short_local(s["created_at"])) + "<small>UTC " + esc(short_utc(s["created_at"])) + "</small></td>"
            "<td>" + (esc(short_local(s["expires_at"])) if s["expires_at"] else "<span class=\"muted\">永久</span>") + "</td>"
            "<td class=\"num\">" + esc(s["hits"]) + "</td></tr>"
            for s in same
        )
        same_html = ('<div class="panel" style="margin-top:16px"><h2 style="margin-top:0">同目标短链（共 '
                     + str(len(same) + 1) + ' 条，另有 ' + str(len(same)) + ' 条重复）</h2>'
                     '<p class="meta" style="margin-top:0">以下记录指向完全相同的目标地址，仅作提示，不会自动合并；如需清理可在列表页逐条删除。</p>'
                     '<div class="table-wrap"><table class="list"><thead><tr><th>短 ID</th><th>创建 (+08)</th><th>过期</th><th class="th-num">访问</th></tr></thead><tbody>'
                     + same_rows + '</tbody></table></div></div>')
    keys = ["id", "mode", "target", "base", "data", "note", "created_at", "created_ip", "source", "actor", "user_agent", "expires_at", "hits", "last_hit_at", "interstitial"]
    rows = "".join(
        "<tr><th>" + esc(k) + "</th><td><pre style=\"margin:0\">" + esc(row[k]) + "</pre></td></tr>" if k in ("target", "data") else
        "<tr><th>" + esc(k) + "</th><td>" + (esc(human_utc(row[k])) + "（" + esc(human_local(row[k])) + "）" if k in ("created_at", "last_hit_at", "expires_at") and row[k] else esc(row[k])) + "</td></tr>"
        for k in keys
    )
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>短链详情 · """ + esc(row["id"]) + """</title><style>""" + ADMIN_CSS + """</style></head>
<body>""" + admin_header("/admin") + """<main>
<h1>短链详情：""" + esc(row["id"]) + """ """ + badge(row) + """</h1>
<p class="meta"><a href=\"""" + esc(BASE_URL) + """/""" + esc(row["id"]) + """\" target="_blank" rel="noreferrer">打开短链</a> · <a href="/admin">返回列表</a></p>
<table>""" + rows + """</table>
""" + qr_block(BASE_URL + "/" + row["id"]) + """
<div class="panel" style="margin-top:16px">
<h2 style="margin-top:0">跳转安全提示页</h2>
<p class="meta" style="margin-top:0">开启后访客打开这条短链会先看到「您即将前往…」确认页（含目标域名、5 秒自动继续 / 立即继续）；关闭则直接 302 跳转。默认关闭。</p>
<form method="post" action="/admin/item/""" + esc(row["id"]) + """/interstitial">
<button class=\"""" + ("btn-danger" if row["interstitial"] else "btn") + """\" type="submit">""" + ("关闭安全提示页（改为直接跳转）" if row["interstitial"] else "开启安全提示页（跳转前先确认）") + """</button>
</form>
</div>
""" + same_html + """
<form method="post" action="/admin/item/""" + esc(row["id"]) + """/delete" style="margin-top:16px">
        <button class="btn-danger" type="submit">删除这条短链</button>
</form>
</main></body></html>"""



def origin_label(row):
    try:
        src = row["source"]
    except (IndexError, KeyError):
        src = None
    if src:
        return "服务：" + str(src)
    ip = row["created_ip"] if "created_ip" in row.keys() else ""
    return "IP：" + (ip or "-")


QR_HTML = """<div class="panel" style="margin-top:16px">
<h2 style="margin-top:0">二维码</h2>
<div id="qr" data-text=\"__QR_TEXT__\" style="line-height:0"></div>
<p class="meta" style="margin-top:10px"><a id="qrdl" href="#" download="qr.png">下载 PNG</a> ·
<button class="btn" type="button" onclick="copyShort(this)">复制短链</button> ·
<span style="font-family:ui-monospace,Consolas,monospace;word-break:break-all">__QR_TEXT__</span></p>
<input id="sl-copy" type="hidden" value="__QR_TEXT__">
<script src="/static/qrcode.js"></script>
<script>
function copyShort(btn) {
  var text = document.getElementById("sl-copy").value;
  var done = function () { btn.textContent = "已复制"; setTimeout(function () { btn.textContent = "复制短链"; }, 1500); };
  if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(text).then(done, done); }
  else { var t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select(); try { document.execCommand("copy"); } catch (e) {} t.remove(); done(); }
}
(function () {
  var host = document.getElementById("qr");
  if (!host || typeof qrcode !== "function") return;
  var text = host.getAttribute("data-text") || "";
  if (!text) return;
  var qr = qrcode(0, "M");
  qr.addData(text);
  qr.make();
  var n = qr.getModuleCount(), quiet = 4, scale = 7;
  var size = (n + quiet * 2) * scale;
  var cv = document.createElement("canvas");
  cv.width = size; cv.height = size;
  var ctx = cv.getContext("2d");
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = "#000";
  for (var r = 0; r < n; r++) { for (var c = 0; c < n; c++) { if (qr.isDark(r, c)) ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale); } }
  host.appendChild(cv);
  var dl = document.getElementById("qrdl");
  if (dl) { dl.href = cv.toDataURL("image/png"); }
})();
</script>
</div>"""


def qr_block(short_url):
    return QR_HTML.replace("__QR_TEXT__", esc(short_url))


EXPIRY_PRESETS = ("30s", "5m", "30m", "1h", "6h", "12h", "1d", "3d", "7d", "14d", "30d", "2w")


def expiry_from_form(form):
    """Convert the picker in /admin/new into an expires_in string understood by parse_expiry."""
    preset = (form.get("expires_preset") or "").strip()
    if preset == "custom":
        num = (form.get("expires_num") or "").strip()
        unit = (form.get("expires_unit") or "").strip().lower()
        if not num:
            raise ValueError("自定义有效期请填写数量（1–99999）")
        if not re.fullmatch(r"[0-9]{1,5}", num) or int(num) <= 0:
            raise ValueError("自定义有效期必须是 1–99999 的整数")
        if unit not in ("s", "m", "h", "d"):
            raise ValueError("自定义有效期的单位无效")
        return num + unit
    if preset and preset not in EXPIRY_PRESETS:
        raise ValueError("过期时间选项无效，请重新选择")
    return preset


def admin_new_page(error=""):
    notice = ('<p style="color:#b42318">' + esc(error) + "</p>") if error else ""
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>新建短链 · 短链管理</title><style>""" + ADMIN_CSS + """</style></head>
<body>""" + admin_header("/admin/new") + """<main>
<h1>新建短链</h1>
""" + notice + """
<div class="panel">
<p class="sub">直接用长链接，或填「页面地址 + JSON」自动拼成 <code>base?c=&lt;urlencoded JSON&gt;</code>。机器调用请走 API 并带 <code>X-Source</code>；这里人工创建会记录你的 IP。</p>
<form method="post" action="/admin/new">
<label>目标长链接（url）<br><textarea name="url" rows="3" cols="70" placeholder="https://test.platformharness.ltd/xxx?c=..."></textarea></label>
<label>或：页面地址（base）<br><input type="text" name="base" style="width:70%" placeholder="https://test.platformharness.ltd/fourier"></label>
<label>对应 JSON（data）<br><textarea name="data" rows="3" cols="70" placeholder='&#123;"points":[1,2,3]&#125;'></textarea></label>
<label>自定义别名（可选）<input type="text" name="alias" placeholder="my-link"></label>
<div class="field">
<span class="lbl">过期时间（可选）</span>
<div class="expiry-row">
<select name="expires_preset" id="expiryPreset" aria-label="过期时间">
<option value="">永不过期</option>
<option value="30s">30 秒</option>
<option value="5m">5 分钟</option>
<option value="30m">30 分钟</option>
<option value="1h">1 小时</option>
<option value="6h">6 小时</option>
<option value="12h">12 小时</option>
<option value="1d">1 天</option>
<option value="3d">3 天</option>
<option value="7d">7 天</option>
<option value="14d">14 天</option>
<option value="30d">30 天</option>
<option value="2w">2 周</option>
<option value="custom">自定义…</option>
</select>
<span id="expiryHint" class="muted"></span>
<span id="expiryCustom" class="expiry-custom">
<input type="number" name="expires_num" min="1" max="99999" value="30" aria-label="自定义数量">
<select name="expires_unit" aria-label="自定义单位"><option value="s">秒</option><option value="m">分钟</option><option value="h">小时</option><option value="d">天</option></select>
<span class="muted">后过期</span>
</span>
</div>
</div>
<script>
(function () {
  var sel = document.getElementById('expiryPreset');
  var box = document.getElementById('expiryCustom');
  var num = box.querySelector('input[name=expires_num]');
  var unit = box.querySelector('select[name=expires_unit]');
  var hint = document.getElementById('expiryHint');
  var STEP = { s: 1, m: 60, h: 3600, d: 86400, w: 604800 };
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function fmt(d) {
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }
  function seconds() {
    var v = sel.value;
    if (v === 'custom') {
      var n = parseInt(num.value, 10);
      return n > 0 ? n * (STEP[unit.value] || 0) : 0;
    }
    var m = /^([0-9]+)([smhdw])$/.exec(v);
    return m ? parseInt(m[1], 10) * STEP[m[2]] : 0;
  }
  function sync() {
    box.classList.toggle('show', sel.value === 'custom');
    var s = seconds();
    hint.textContent = s > 0 ? '预计 ' + fmt(new Date(Date.now() + s * 1000)) + ' 过期' : '永不过期';
  }
  sel.addEventListener('change', sync);
  num.addEventListener('input', sync);
  unit.addEventListener('change', sync);
  window.addEventListener('load', sync);
  sync();
})();
</script>
<label>备注（可选）<input type="text" name="note" placeholder="给谁用、什么场景"></label>
<label>来源标记（可选）<input type="text" name="source" placeholder="如 admin-console"></label>
<label><input type="checkbox" name="interstitial" value="1"> <b>跳转前显示安全提示页</b>（默认关闭；开启后访客先看到「您即将前往…」确认页，其他短链直接秒跳）</label>
<label><input type="checkbox" name="allow_external" value="1" checked> <b>允许站外域名</b>（目标可以是 platformharness.ltd 之外的任意站点；管理员默认允许，取消勾选则按白名单）</label>
<button class="btn-primary" type="submit">创建并生成二维码</button>
</form>
</div>
<p class="meta"><a href="/admin">返回列表</a></p>
</main></body></html>"""


def admin_created_page(result):
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>创建成功 · """ + esc(result["id"]) + """</title><style>""" + ADMIN_CSS + """</style></head>
<body><main>
<h1>创建成功：""" + esc(result["id"]) + """</h1>
<table>
<tr><th>短链</th><td><b style="font-size:15px">""" + esc(result["short"]) + """</b></td></tr>
<tr><th>目标地址</th><td style="word-break:break-all">""" + esc(result["target"]) + """</td></tr>
<tr><th>过期时间</th><td>""" + (esc(result["expires_at"]) + " (UTC)" if result.get("expires_at") else "永久") + """</td></tr>
<tr><th>来源</th><td>""" + ("服务：" + esc(result.get("source")) if result.get("source") else "人工（已记录 IP）") + """</td></tr>
</table>
""" + qr_block(result["short"]) + """
<p class="meta"><a href="/admin/item/""" + esc(result["id"]) + """>查看详情</a> ·
<a href="/admin/new">再建一条</a> · <a href="/admin">返回列表</a></p>
</main></body></html>"""


def power_page():
    on = service_enabled()
    state = "运行中 (Running)" if on else "已停用 (Disabled)"
    tone = "#18794e" if on else "#b42318"
    action = "0" if on else "1"
    label = "停用服务" if on else "启用服务"
    btn = '<button class="' + ("btn-danger" if on else "btn-primary") + '" type="submit">' + label + "</button>"
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>服务启停 · 短链管理</title><style>""" + ADMIN_CSS + """</style></head>
<body>""" + admin_header("/admin/power") + """<main>
<h1>服务启停</h1>
<div class="panel">
<p>当前状态：<b style="color:""" + tone + """">""" + state + """</b></p>
<p>停用后：<code>/api/create</code>、<code>/api/create/batch</code>、<code>/api/item/&lt;id&gt;</code> 返回 503；短链跳转显示“服务已暂停”页面；首页状态改为已停用。管理端本身始终可用，方便随时恢复。</p>
<form method="post" action="/admin/power">
<input type="hidden" name="enabled" value='""" + action + """'>
""" + btn + """
</form>
</div>
<p class="meta"><a href="/admin">返回列表</a> · <a href="/" target="_blank" rel="noreferrer">打开首页</a> · <a href="/admin/logout">退出</a></p>
</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "harness-short/2.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def serve_static(self, name, ctype):
        import os as _os
        path = _os.path.join(DATA_DIR, name)
        if not _os.path.isfile(path):
            return self.send_json(404, {"error": "not_found"})
        with open(path, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(body)

    def client_ip(self):
        real = self.headers.get("X-Real-IP")
        peer = real.strip() if real else ""
        forwarded = self.headers.get("X-Forwarded-For", "")
        if forwarded:
            peer = forwarded.split(",")[0].strip()
        if not peer:
            peer = self.client_address[0]
        # 站点经 Cloudflare 代理：边缘地址会在 X-Real-IP/直连地址里，
        # 真实访客 IP 由 CF-Connecting-IP 带给源站。
        cf_ip = self.headers.get("CF-Connecting-IP")
        if cf_ip and is_cf_ip(peer):
            try:
                ipaddress.ip_address(cf_ip.strip())
                return cf_ip.strip()
            except ValueError:
                pass
        return peer

    def cors_headers(self):
        origin = self.headers.get("Origin", "")
        if origin in CORS_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
            self.send_header("Access-Control-Max-Age", "86400")

    def send_json(self, status, payload, extra=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.cors_headers()
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, status, html):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def redirect_to(self, location):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def is_admin(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer ") and hmac.compare_digest(auth[7:].strip(), ADMIN_TOKEN):
            return True
        for part in self.headers.get("Cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE_NAME and hmac.compare_digest(value.strip(), COOKIE_VALUE):
                return True
        return False

    def query(self):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, keep_blank_values=True)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.cors_headers()
        self.end_headers()

    def do_HEAD(self):
        self.do_GET(head_only=True)

    def do_GET(self, head_only=False):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = self.query()
        supplied_token = (query.get("token") or [""])[0]
        if supplied_token and hmac.compare_digest(supplied_token, ADMIN_TOKEN) and path.startswith("/admin"):
            self.send_response(302)
            self.send_header("Location", path)
            self.send_header("Set-Cookie", COOKIE_NAME + "=" + COOKIE_VALUE + "; Path=/; Max-Age=604800; HttpOnly; Secure; SameSite=Lax")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/":
            return self.send_html(200, info_html())
        if path == "/api/status":
            return self.send_json(200, {"service": "shortlink", "enabled": service_enabled(), "status": "running" if service_enabled() else "disabled"})
        if path == "/static/qrcode.js":
            return self.serve_static("qrcode.js", "application/javascript")
        if path == "/healthz":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path == "/robots.txt":
            body = b"User-agent: *\nDisallow: /\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/admin/logout":
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", COOKIE_NAME + "=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/admin":
            supplied = (query.get("token") or [""])[0]
            if supplied and hmac.compare_digest(supplied, ADMIN_TOKEN):
                self.send_response(302)
                self.send_header("Location", "/admin")
                self.send_header("Set-Cookie", COOKIE_NAME + "=" + COOKIE_VALUE + "; Path=/; Max-Age=604800; HttpOnly; Secure; SameSite=Lax")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请使用 <code>/admin?token=...</code> 访问，令牌保存在服务器 <code>/data/admin.token</code>。"))
            return self.render_admin(query)
        if path == "/admin/policy":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            return self.send_html(200, policy_page())
        if path == "/admin/new":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            return self.send_html(200, admin_new_page())
        if path == "/admin/power":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            return self.send_html(200, power_page())
        if path.startswith("/admin/item/"):
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            link_id = path.split("/")[3].lower()
            row = db().execute("SELECT * FROM links WHERE id=?", [link_id]).fetchone()
            if not row:
                return self.send_html(404, message_page("短链不存在", "没有这条记录。"))
            return self.send_html(200, item_page(row))
        if path.startswith("/api/admin/"):
            return self.handle_admin_api(path, query)
        if path.startswith("/api/item/"):
            if not service_enabled():
                return self.send_json(503, {"error": "service_disabled"})
            link_id = path.split("/")[3].lower()
            row = db().execute("SELECT * FROM links WHERE id=?", [link_id]).fetchone()
            if not row:
                return self.send_json(404, {"error": "not_found"})
            meta = {k: row[k] for k in ("id", "mode", "target", "created_at", "expires_at", "hits", "last_hit_at", "interstitial")}
            meta["status"] = classify(row)
            meta["short"] = BASE_URL + "/" + row["id"]
            return self.send_json(200, meta)
        if path == "/api/page/status":
            return self.handle_page_status()
        if path == "/api/create":
            spec = {k: v[0] for k, v in query.items()}
            return self.handle_create(spec, self.client_ip())
        raw = path.lstrip("/").lower()
        if PATH_ID_RE.match(raw):
            direct = (query.get("go") or [""])[0] == "1"
            return self.handle_redirect(raw, direct)
        return self.send_html(404, message_page("页面不存在", "这个短地址没有对应的记录，或路径不正确。"))

    def handle_admin_api(self, path, query):
        if not self.is_admin():
            return self.send_json(401, {"error": "unauthorized"})
        conn = db()
        if path == "/api/admin/power":
            return self.send_json(200, {"enabled": service_enabled(), "status": "running" if service_enabled() else "disabled"})
        if path == "/api/admin/list":
            status = (query.get("status") or ["all"])[0]
            q = (query.get("q") or [""])[0].strip()
            limit = min(500, max(1, to_int((query.get("limit") or ["100"])[0], 100)))
            offset = max(0, to_int((query.get("offset") or ["0"])[0], 0))
            where, args = [], []
            if q:
                where.append("(id LIKE ? OR target LIKE ? OR note LIKE ?)")
                args.extend(["%" + q + "%", "%" + q + "%", "%" + q + "%"])
            now = now_iso()
            if status == "active":
                where.append("(expires_at IS NULL OR expires_at > ?)")
                args.append(now)
            elif status == "expired":
                where.append("expires_at IS NOT NULL AND expires_at <= ?")
                args.append(now)
            clause = (" WHERE " + " AND ".join(where)) if where else ""
            total = conn.execute("SELECT COUNT(*) FROM links" + clause, args).fetchone()[0]
            rows = conn.execute("SELECT * FROM links" + clause + " ORDER BY created_at DESC LIMIT ? OFFSET ?", args + [limit, offset]).fetchall()
            return self.send_json(200, {"items": [dict(r) for r in rows], "count": len(rows), "total": total})
        if path == "/api/admin/export":
            rows = conn.execute("SELECT * FROM links ORDER BY created_at ASC").fetchall()
            payload = json.dumps({"exported_at": now_iso(), "base_url": BASE_URL, "settings": Settings, "items": [dict(r) for r in rows]}, ensure_ascii=False, indent=1).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=shortlinks.json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return self.wfile.write(payload)
        if path == "/api/admin/settings":
            return self.send_json(200, Settings)
        return self.send_json(404, {"error": "not_found"})

    def render_admin(self, query):
        conn = db()
        page = max(1, to_int((query.get("page") or ["1"])[0], 1))
        q = (query.get("q") or [""])[0].strip()
        status = (query.get("status") or ["all"])[0]
        if status not in ("all", "active", "expired"):
            status = "all"
        where, args = [], []
        now = now_iso()
        if q:
            where.append("(id LIKE ? OR target LIKE ? OR note LIKE ?)")
            args.extend(["%" + q + "%", "%" + q + "%", "%" + q + "%"])
        if status == "active":
            where.append("(expires_at IS NULL OR expires_at > ?)")
            args.append(now)
        elif status == "expired":
            where.append("expires_at IS NOT NULL AND expires_at <= ?")
            args.append(now)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        total = conn.execute("SELECT COUNT(*) FROM links" + clause, args).fetchone()[0]
        rows = conn.execute("SELECT * FROM links" + clause + " ORDER BY created_at DESC LIMIT ? OFFSET ?", args + [PAGE_SIZE, (page - 1) * PAGE_SIZE]).fetchall()
        stats = {
            "total": conn.execute("SELECT COUNT(*) FROM links").fetchone()[0],
            "active": conn.execute("SELECT COUNT(*) FROM links WHERE expires_at IS NULL OR expires_at > ?", [now]).fetchone()[0],
            "expired": conn.execute("SELECT COUNT(*) FROM links WHERE expires_at IS NOT NULL AND expires_at <= ?", [now]).fetchone()[0],
            "aliases": conn.execute("SELECT COUNT(*) FROM links WHERE custom=1").fetchone()[0],
            "hits": conn.execute("SELECT COALESCE(SUM(hits),0) FROM links").fetchone()[0],
        }
        return self.send_html(200, admin_page(rows, total, page, {
                "q": q,
                "status": status,
            }, stats))

    def read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            raise ValueError("payload_too_large")
        return self.rfile.read(length) if length else b"{}"

    def handle_create(self, spec, ip):
        if not service_enabled():
            return self.send_json(503, {"error": "service_disabled", "message": "短链服务当前已停用"})
        origin = self.headers.get("Origin", "")
        if origin and origin not in CORS_ORIGINS:
            return self.send_json(403, {"error": "origin_not_allowed", "origin": origin})
        if not check_rate(ip):
            return self.send_json(429, {"error": "rate_limited", "message": "每分钟最多 " + str(RATE_LIMIT) + " 次"})
        try:
            result = create_link(spec, ip, self.headers.get("User-Agent"), source=self.headers.get("X-Source"), actor="api", allow_external=external_allowed(self.is_admin()))
        except PermissionError:
            return self.send_json(403, {"error": "host_not_allowed", "allowed": list(ALLOWED_HOSTS)})
        except ValueError as exc:
            message = str(exc)
            if message == "invalid_body":
                return self.send_json(400, {"error": "invalid_body"})
            if "payload_too_large" in message:
                return self.send_json(413, {"error": "payload_too_large"})
            code = "invalid_request"
            if message.startswith("alias"):
                code = "invalid_alias"
            elif "url 超过" in message:
                code = "target_too_long"
            elif "data 超过" in message:
                code = "data_too_long"
            elif "最终 URL" in message:
                code = "target_too_long"
            elif "expires" in message:
                code = "invalid_expiry"
            return self.send_json(400, {"error": code, "message": message})
        except RuntimeError:
            return self.send_json(503, {"error": "id_collision"})
        except sqlite3.Error:
            return self.send_json(503, {"error": "storage_error", "message": "存储暂时不可用，稍后再试"})
        log("created " + result["id"] + " mode=" + result["mode"] + " alias=" + str(result["alias"]) + " ip=" + ip)
        return self.send_json(201, result)

    def handle_page_status(self):
        remaining = unlock_remaining(self.client_ip())
        return self.send_json(200, {"unlocked": remaining > 0, "remaining": remaining})

    def handle_page_poke(self):
        ip = self.client_ip()
        if not check_rate(ip):
            return self.send_json(429, {"error": "rate_limited"})
        return self.send_json(200, page_poke(ip))

    def handle_page_create(self, raw):
        if not service_enabled():
            return self.send_json(503, {"error": "service_disabled", "message": "短链服务当前已停用"})
        origin = self.headers.get("Origin", "")
        if origin and origin not in CORS_ORIGINS:
            return self.send_json(403, {"error": "origin_not_allowed"})
        ip = self.client_ip()
        if not check_rate(ip):
            return self.send_json(429, {"error": "rate_limited", "message": "操作太频繁，稍后再试"})
        try:
            spec = json.loads(raw.decode("utf-8", "replace") or "{}")
        except (ValueError, UnicodeDecodeError):
            return self.send_json(400, {"error": "invalid_body"})
        if not isinstance(spec, dict):
            return self.send_json(400, {"error": "invalid_body"})
        url = str(spec.get("url") or "").strip()
        if not url:
            return self.send_json(400, {"error": "url_required", "message": "请输入要缩短的链接"})
        if len(url) > MAX_TARGET_LEN:
            return self.send_json(400, {"error": "target_too_long"})
        parts = urllib.parse.urlsplit(url)
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("http", "https") or not host:
            return self.send_json(400, {"error": "invalid_url", "message": "只接受 http / https 地址"})
        unlocked = unlock_remaining(ip) > 0
        if not unlocked and not host_allowed(host):
            return self.send_json(403, {
                "error": "host_not_allowed",
                "message": "测试页只收 platformharness.ltd 站内地址",
                "allowed": [h.lstrip(".") for h in ALLOWED_HOSTS],
            })
        expiry = str(spec.get("expires_in") or "").strip().lower()
        if expiry in ("", "never", "0", "永久"):
            expiry = "never"
        elif expiry not in ("1h", "6h", "1d", "7d", "30d"):
            return self.send_json(400, {"error": "invalid_expiry", "message": "有效期只支持 1 小时 / 1 天 / 7 天 / 30 天 / 永久"})
        try:
            result = create_link({"url": url, "note": "测试页生成", "expires_in": expiry}, ip, self.headers.get("User-Agent"),
                                 allow_alias=False, source="test-page", actor="page", allow_external=True)
        except PermissionError:
            return self.send_json(403, {"error": "host_not_allowed", "message": "测试页只收 platformharness.ltd 站内地址"})
        except ValueError as exc:
            return self.send_json(400, {"error": "invalid_request", "message": str(exc)})
        except RuntimeError:
            return self.send_json(503, {"error": "id_collision"})
        log("page created " + result["id"] + " ip=" + ip + " host=" + host + " unlocked=" + str(unlocked) + " ttl=" + expiry)
        result["ip_masked"] = mask_ip(ip)
        return self.send_json(201, result)

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            raw = self.read_body()
        except ValueError:
            return self.send_json(413, {"error": "payload_too_large"})
        ctype = (self.headers.get("Content-Type") or "").lower()
        form_mode = "application/x-www-form-urlencoded" in ctype
        if path == "/api/create":
            try:
                spec = parse_spec(raw, form_mode)
            except (ValueError, UnicodeDecodeError):
                return self.send_json(400, {"error": "invalid_json"})
            return self.handle_create(spec, self.client_ip())
        if path == "/api/page/create":
            return self.handle_page_create(raw)
        if path == "/api/page/poke":
            return self.handle_page_poke()
        if path == "/api/page/status":
            return self.handle_page_status()
        if path == "/api/create/batch":
            origin = self.headers.get("Origin", "")
            if origin and origin not in CORS_ORIGINS:
                return self.send_json(403, {"error": "origin_not_allowed"})
            if not service_enabled():
                return self.send_json(503, {"error": "service_disabled", "message": "短链服务当前已停用"})
            try:
                spec = parse_spec(raw, form_mode)
            except (ValueError, UnicodeDecodeError):
                return self.send_json(400, {"error": "invalid_json"})
            items = spec.get("items") if isinstance(spec, dict) else None
            if not isinstance(items, list) or not items:
                return self.send_json(400, {"error": "missing_items"})
            if len(items) > BATCH_LIMIT:
                return self.send_json(413, {"error": "too_many_items", "max": BATCH_LIMIT})
            ip = self.client_ip()
            if not check_rate(ip, len(items)):
                return self.send_json(429, {"error": "rate_limited"})
            results = []
            for item in items:
                try:
                    results.append(dict(ok=True, **create_link(item, ip, self.headers.get("User-Agent"), source=self.headers.get("X-Source"), actor="api", allow_external=external_allowed(self.is_admin()))))
                except PermissionError:
                    results.append({"ok": False, "error": "host_not_allowed"})
                except (ValueError, RuntimeError) as exc:
                    results.append({"ok": False, "error": str(exc)[:200]})
            created = sum(1 for r in results if r.get("ok"))
            return self.send_json(201, {"created": created, "failed": len(results) - created, "items": results})
        if path == "/admin/new":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            spec = {"alias": form.get("alias"), "note": form.get("note"), "interstitial": form.get("interstitial") or ""}
            if (form.get("url") or "").strip():
                spec["url"] = form["url"].strip()
            elif (form.get("base") or "").strip():
                spec["base"] = form["base"].strip()
                data_text = (form.get("data") or "").strip()
                if data_text:
                    try:
                        spec["data"] = json.loads(data_text)
                    except ValueError:
                        return self.send_html(400, admin_new_page("data 不是合法 JSON"))
            else:
                return self.send_html(400, admin_new_page("请填写长链接，或页面地址 + JSON"))
            try:
                spec["expires_in"] = expiry_from_form(form)
                result = create_link(spec, self.client_ip(), self.headers.get("User-Agent"), source=form.get("source") or None, actor="admin", allow_external=(form.get("allow_external") in ("1", "on", "true") or external_allowed(True)))
            except PermissionError:
                return self.send_html(403, admin_new_page("目标主机不在白名单：勾选上方「允许站外域名」后重试，或到 /admin/policy 把「站外目标策略」设为 admin/all"))
            except Exception as exc:
                return self.send_html(400, admin_new_page(str(exc)[:200]))
            log("created " + result["id"] + " by admin ip=" + self.client_ip())
            return self.send_html(200, admin_created_page(result))
        if path == "/api/admin/power":
            if not self.is_admin():
                return self.send_json(401, {"error": "unauthorized"})
            try:
                spec = parse_spec(raw, form_mode)
            except (ValueError, UnicodeDecodeError):
                return self.send_json(400, {"error": "invalid_json"})
            raw_value = spec.get("enabled")
            if isinstance(raw_value, str):
                enabled = raw_value.strip().lower() in ("1", "true", "on", "yes", "enable", "enabled")
            else:
                enabled = bool(raw_value)
            save_settings({"service_enabled": 1 if enabled else 0})
            log("service " + ("enabled" if enabled else "disabled"))
            return self.send_json(200, {"enabled": service_enabled(), "status": "running" if service_enabled() else "disabled"})
        if path == "/admin/power":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            enabled = str(form.get("enabled", "")).strip().lower() in ("1", "true", "on", "yes")
            save_settings({"service_enabled": 1 if enabled else 0})
            log("service " + ("enabled" if enabled else "disabled"))
            return self.redirect_to("/admin/power")
        if path == "/api/admin/delete":
            if not self.is_admin():
                return self.send_json(401, {"error": "unauthorized"})
            try:
                spec = parse_spec(raw, form_mode)
            except (ValueError, UnicodeDecodeError):
                return self.send_json(400, {"error": "invalid_json"})
            ids = spec.get("ids")
            if not isinstance(ids, list):
                ids = [spec.get("id")]
            ids = [str(i).strip().lower() for i in ids if i]
            if not ids:
                return self.send_json(400, {"error": "invalid_id"})
            conn = db()
            deleted = 0
            for link_id in ids:
                deleted += conn.execute("DELETE FROM links WHERE id=?", [link_id]).rowcount
                cache_drop(link_id)
            return self.send_json(200, {"deleted": deleted, "ids": ids})
        if path == "/api/admin/purge":
            if not self.is_admin():
                return self.send_json(401, {"error": "unauthorized"})
            conn = db()
            now = now_iso()
            meta = self.headers.get("Content-Type", "").lower()
            if "application/json" in meta:
                try:
                    spec = json.loads(raw.decode("utf-8") or "{}")
                except ValueError:
                    spec = {}
            else:
                spec = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            if spec.get("expired") in (True, "1", 1, "true"):
                deleted = conn.execute("DELETE FROM links WHERE expires_at IS NOT NULL AND expires_at <= ?", [now]).rowcount
            elif spec.get("older_than_days") not in (None, ""):
                days = max(0, to_int(spec.get("older_than_days"), 0))
                cutoff = (now_dt() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
                deleted = conn.execute("DELETE FROM links WHERE created_at < ?", [cutoff]).rowcount
            else:
                return self.send_json(400, {"error": "missing_criteria"})
            with _cache_lock:
                _cache.clear()
            if (spec.get("redirect") or self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded")):
                return self.redirect_to("/admin")
            return self.send_json(200, {"deleted": deleted})
        if path == "/api/admin/import":
            if not self.is_admin():
                return self.send_json(401, {"error": "unauthorized"})
            try:
                spec = parse_spec(raw, form_mode)
            except (ValueError, UnicodeDecodeError):
                return self.send_json(400, {"error": "invalid_json"})
            items = spec.get("items") if isinstance(spec, dict) else None
            if not isinstance(items, list) or not items:
                return self.send_json(400, {"error": "missing_items"})
            if len(items) > IMPORT_LIMIT:
                return self.send_json(413, {"error": "too_many_items", "max": IMPORT_LIMIT})
            ip = self.client_ip()
            results = []
            for item in items:
                try:
                    results.append(dict(ok=True, **create_link(item, ip, "admin-import", source=str(item.get("source") or "") or None, actor="admin", allow_external=True)))
                except Exception as exc:
                    results.append({"ok": False, "error": str(exc)[:200]})
            created = sum(1 for r in results if r.get("ok"))
            return self.send_json(201, {"created": created, "failed": len(results) - created, "items": results})
        if path == "/admin/import":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            try:
                items = json.loads(form.get("items") or "[]")
            except ValueError:
                return self.send_html(400, message_page("导入失败", "JSON 解析失败，请检查数组格式。"))
            if not isinstance(items, list) or not items or len(items) > IMPORT_LIMIT:
                return self.send_html(400, message_page("导入失败", "需要一个非空 JSON 数组，最多 " + str(IMPORT_LIMIT) + " 条。"))
            created = 0
            for item in items:
                try:
                    create_link(item, self.client_ip(), "admin-import", source=str(item.get("source") or "") or None, actor="admin", allow_external=True)
                    created += 1
                except Exception:
                    pass
            return self.redirect_to("/admin")
        if path == "/admin/policy":
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            values = {
                "default_ttl_days": max(0, to_int(form.get("default_ttl_days"), Settings["default_ttl_days"])),
                "max_ttl_days": max(0, to_int(form.get("max_ttl_days"), Settings["max_ttl_days"])),
                "retention_days": max(0, to_int(form.get("retention_days"), Settings["retention_days"])),
                "id_length": min(ID_MAX, max(ID_MIN, to_int(form.get("id_length"), Settings["id_length"]))),
                "external_mode": (form.get("external_mode") if form.get("external_mode") in ("off", "admin", "all") else Settings.get("external_mode", "admin")),
            }
            save_settings(values)
            log("policy updated: " + json.dumps(values))
            return self.redirect_to("/admin/policy")
        if path.startswith("/admin/item/") and path.endswith("/interstitial"):
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            link_id = path.split("/")[3].lower()
            row = db().execute("SELECT interstitial FROM links WHERE id=?", [link_id]).fetchone()
            if row:
                db().execute("UPDATE links SET interstitial=? WHERE id=?", [0 if row["interstitial"] else 1, link_id])
                cache_drop(link_id)
                log("interstitial " + ("off" if row["interstitial"] else "on") + " " + link_id)
            return self.redirect_to("/admin/item/" + link_id)
        if path.startswith("/admin/item/") and path.endswith("/delete"):
            if not self.is_admin():
                return self.send_html(401, message_page("需要访问令牌", "请先登录管理端。"))
            link_id = path.split("/")[3].lower()
            db().execute("DELETE FROM links WHERE id=?", [link_id])
            cache_drop(link_id)
            return self.redirect_to("/admin")
        return self.send_json(404, {"error": "not_found"})

    def handle_redirect(self, link_id, direct=False):
        if not service_enabled():
            return self.send_html(503, message_page("服务已暂停", "短链服务当前已停用，暂时无法跳转。", "管理员可在 /admin/power 重新启用。"))
        rec = cache_get(link_id)
        if rec is None:
            row = db().execute("SELECT * FROM links WHERE id=?", [link_id]).fetchone()
            if not row:
                return self.send_html(404, message_page("短链不存在", "这个短地址没有对应的记录，可能已被删除或从未创建。"))
            if is_expired(row):
                return self.send_html(410, message_page("短链已过期", "这条短链已超过有效期（" + esc(row["expires_at"]) + " UTC），无法继续跳转。"))
            rec = {"target": row["target"], "expires_at": row["expires_at"], "interstitial": int(row["interstitial"] or 0)}
            cache_put(link_id, rec["target"], rec["expires_at"], rec["interstitial"])
        elif is_expired(rec):
            cache_drop(link_id)
            return self.send_html(410, message_page("短链已过期", "这条短链已超过有效期，无法继续跳转。"))
        try:
            db().execute("UPDATE links SET hits=hits+1, last_hit_at=? WHERE id=?", [now_iso(), link_id])
        except sqlite3.Error:
            pass
        if rec.get("interstitial") and not direct:
            return self.send_html(200, safety_page(link_id, rec["target"]))
        self.send_response(302)
        self.send_header("Location", rec["target"])
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()


def main():
    init_db()
    log("token file: " + TOKEN_PATH)
    log("allow hosts: " + ",".join(ALLOWED_HOSTS))
    log("settings: " + json.dumps(Settings))
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    log("listening on " + HOST + ":" + str(PORT))
    server.serve_forever()


if __name__ == "__main__":
    main()
