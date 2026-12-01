"""管理员：平台统计 / 系统监控 / 角色列表"""
import asyncio
from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...config import settings
from ...database import get_db
from ...models import Role, User
from ...schemas import AdminStats, RoleOut, SystemStatus
from ...security import ROLE_ADMIN, ROLE_SUPER_ADMIN
from ...services import cache, monitor
from ._common import require_admin

router = APIRouter()

_ADMIN_ROLES = (ROLE_ADMIN, ROLE_SUPER_ADMIN)


@router.get("/stats", response_model=AdminStats, summary="平台统计")
async def admin_stats(db: AsyncSession = Depends(get_db), current_user: User = Depends(require_admin)):
    """一次聚合查询出全部指标（原来 4 条独立 COUNT）"""
    now = datetime.now(timezone.utc)
    today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    admins_subquery = (
        select(func.count())
        .select_from(User)
        .join(Role, User.role_id == Role.id)
        .where(Role.name.in_(_ADMIN_ROLES))
        .scalar_subquery()
    )
    row = (
        await db.execute(
            select(
                func.count(User.uid),
                func.sum(case((User.created_time >= today_start, 1), else_=0)),
                func.sum(case((User.is_active.is_(True), 1), else_=0)),
                admins_subquery,
            )
        )
    ).one()
    return AdminStats(
        total_users=int(row[0] or 0),
        today_new_users=int(row[1] or 0),
        active_users=int(row[2] or 0),
        admin_users=int(row[3] or 0),
    )


@router.get("/system/status", response_model=SystemStatus, summary="系统监控")
async def admin_system_status(current_user: User = Depends(require_admin)):
    """采集宿主机指标较慢（网络速率要两次采样），做 5 秒缓存"""
    cached = cache.get("admin:system:status", settings.SYSTEM_STATUS_CACHE_SECONDS)
    if cached is not None:
        return cached
    data = await asyncio.to_thread(monitor.get_system_status)
    cache.put("admin:system:status", data)
    return data


@router.get("/roles", response_model=list[RoleOut], summary="角色列表")
async def admin_roles(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(select(Role).options(selectinload(Role.permissions)).order_by(Role.created_time))
    return result.scalars().all()
