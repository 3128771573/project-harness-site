"""仅在空库中按部署方提供的环境变量创建首个超级管理员。"""
import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import Role, User
from .schemas import AdminUserCreate
from .security import hash_password, validate_password_policy


async def ensure_superadmin(db: AsyncSession):
    if (await db.execute(select(func.count()).select_from(User))).scalar_one():
        return
    if not settings.SUPERADMIN_USERNAME or not settings.SUPERADMIN_PASSWORD:
        logging.getLogger(__name__).warning("空数据库尚未创建账号，请配置 SUPERADMIN_USERNAME / SUPERADMIN_PASSWORD 后重启")
        return
    payload = AdminUserCreate(username=settings.SUPERADMIN_USERNAME, password=settings.SUPERADMIN_PASSWORD,
                              email=settings.SUPERADMIN_EMAIL or None, role="super_admin")
    error = validate_password_policy(payload.password)
    if error:
        raise ValueError(error)
    role = (await db.execute(select(Role).where(Role.name == "super_admin"))).scalar_one()
    db.add(User(username=payload.username.lower(), email=payload.email.lower() if payload.email else None,
                password_hash=hash_password(payload.password), role_id=role.id,
                password_changed_at=datetime.now(timezone.utc)))
    await db.commit()
