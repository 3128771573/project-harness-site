"""Deployment-only hook: changes only its own rule; never closes manual maintenance.

Run inside the backend container: python -m app.maintenance_cli begin|end RELEASE.
An interrupted deployment leaves the rule on for owner review, rather than reopening a broken site.
"""
import asyncio
import re
import sys
from datetime import datetime, timezone
from sqlalchemy import select
from .database import SessionLocal
from .models import MaintenanceRule
from .services.audit import record_audit


async def run(action, release):
    if action not in ("begin", "end") or not re.fullmatch(r"[0-9]{8}-[0-9]{6}", release):
        raise ValueError("Expected begin|end and a release timestamp")
    async with SessionLocal() as db:
        row = (await db.execute(select(MaintenanceRule).where(MaintenanceRule.key == "deployment").with_for_update())).scalar_one_or_none()
        if action == "begin":
            if row and row.enabled:
                raise RuntimeError("Another deployment maintenance is active; inspect before retrying")
            if not row:
                row = MaintenanceRule(key="deployment", title="网站正在更新", reason=f"正在部署 {release}，更新验证完成后会自动恢复。", enabled=True)
                db.add(row)
            else:
                row.enabled = True
                row.reason = f"正在部署 {release}，更新验证完成后会自动恢复。"
                row.starts_at = row.ends_at = None
                row.version += 1
        elif row and row.enabled:
            if release not in row.reason:
                raise RuntimeError("Release does not own this maintenance window")
            row.enabled = False
            row.version += 1
        else:
            return
        row.updated_at = datetime.now(timezone.utc)
        await record_audit(db, actor=None, action="maintenance.deploy." + action, resource="maintenance", detail=release)
        await db.commit()


if __name__ == "__main__":
    asyncio.run(run(*sys.argv[1:]))
