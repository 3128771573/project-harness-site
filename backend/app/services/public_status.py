"""Local checks only. Gaps are unknown, and sample success is not an SLA."""
import asyncio
import logging
import os
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import delete, select, text
from ..config import settings
from ..database import SessionLocal
from ..models import StatusSample
from . import geolocation
from .maintenance import availability, utc

logger = logging.getLogger("harness.status")
BOOT_TIME = datetime.now(timezone.utc)
BOOT_CLOCK = time.monotonic()
LATEST = None
NAMES = {"api": "应用进程", "database": "数据服务", "storage": "附件存储", "ip_database": "登录地区查询"}


async def sample_once(factory=None):
    global LATEST
    factory = factory or SessionLocal
    checks = {"api": "operational"}
    try:
        async with factory() as db:
            await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=4)
        checks["database"] = "operational"
    except Exception:
        checks["database"] = "unavailable"
    folder = Path(settings.UPLOAD_DIR)
    try:
        checks["storage"] = "operational" if folder.is_dir() and os.access(folder, os.R_OK | os.W_OK) and shutil.disk_usage(folder).free > 100 * 1024 * 1024 else "degraded"
    except OSError:
        checks["storage"] = "unavailable"
    state = geolocation.status()
    checks["ip_database"] = "operational" if state.get("ipv4_ready") and state.get("ipv6_ready") else "degraded"
    LATEST = {"checked_at": datetime.now(timezone.utc), "components": checks}
    try:
        async with factory() as db:
            db.add(StatusSample(**LATEST))
            await db.execute(delete(StatusSample).where(StatusSample.checked_at < LATEST["checked_at"] - timedelta(days=30)))
            await db.commit()
    except Exception:
        logger.warning("状态样本未能保存；当前检查仍可读取")
    return LATEST


async def status_loop():
    while True:
        try:
            await sample_once()
        except Exception:
            logger.exception("状态采样失败")
        await asyncio.sleep(60)


async def payload(db):
    now = datetime.now(timezone.utc)
    latest = LATEST
    rows = []
    maintenance = None
    try:
        rows = (await db.execute(select(StatusSample).where(StatusSample.checked_at >= now - timedelta(days=7)).order_by(StatusSample.checked_at))).scalars().all()
        maintenance = (await availability(db))["maintenance"]
    except Exception:
        await db.rollback()
    if not latest and rows:
        latest = {"checked_at": utc(rows[-1].checked_at), "components": rows[-1].components}
    stale = not latest or (now - utc(latest["checked_at"])).total_seconds() > 180
    components = [{"key": key, "name": name, "status": "unknown" if stale else latest["components"].get(key, "unknown")} for key, name in NAMES.items()]
    days = {}
    for i in range(6, -1, -1):
        day = (now + timedelta(hours=8) - timedelta(days=i)).date().isoformat()
        days[day] = {"date": day, "samples": 0, "passed": 0, "issues": 0}
    for row in rows:
        day = (utc(row.checked_at) + timedelta(hours=8)).date().isoformat()
        if day not in days:
            continue
        days[day]["samples"] += 1
        days[day]["passed" if all(v == "operational" for v in row.components.values()) else "issues"] += 1
    return {"server_time": now, "booted_at": BOOT_TIME, "process_uptime_seconds": int(time.monotonic() - BOOT_CLOCK),
            "checked_at": latest["checked_at"] if latest else None, "stale": stale, "interval_seconds": 60,
            "components": components, "history": list(days.values()), "maintenance": maintenance,
            "measurement": "进程内部每分钟自检；历史仅表示已收到的样本，断电、停机和未采样时段未知。不是公网可用率或服务承诺。"}
