"""登录日志记录工具"""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import LoginLog, User
from .client import parse_device as _parse_device


async def record_login(
    db: AsyncSession,
    *,
    email: str | None = None,
    uid: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    success: bool,
    reason: str | None = None,
    commit: bool = True,
):
    db.add(
        LoginLog(
            uid=uid,
            email=email,
            ip=ip,
            user_agent=user_agent,
            device=_parse_device(user_agent),
            success=success,
            reason=reason,
        )
    )
    if commit:
        await db.commit()


async def update_last_login(db: AsyncSession, user: User, ip: str | None, commit: bool = True):
    user.last_login_time = datetime.now(timezone.utc)
    user.last_login_ip = ip
    if commit:
        await db.commit()
