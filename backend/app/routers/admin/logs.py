"""管理员：日志中心（登录日志 / 审计日志 / 访问记录）

访问记录是全站写入量最大的表，所以：
- 统计用一条聚合 SQL（原来 5 条 COUNT 全表扫）；
- 聚合结果按 VISITS_STATS_CACHE_SECONDS 缓存，翻页不再重复扫表；
- 分页 total 直接 COUNT+WHERE，不再包一层带 ORDER BY 的子查询。
"""
from datetime import datetime, time, timezone, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import case, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import settings
from ...database import get_db
from ...deps import require_roles
from ...models import AuditLog, LoginLog, User, VisitLog
from ...schemas import (
    AdminLoginLogItem,
    AdminLoginLogList,
    AuditLogItem,
    AuditLogList,
    VisitLogItem,
    VisitLogList,
    VisitStats,
)
from ...services import cache
from ._common import require_admin

router = APIRouter()

@router.get('/subdomain-visits', summary='子域名 HTTP 访问记录（仅超级管理员）')
async def subdomain_visits(page: int=Query(1,ge=1),page_size: int=Query(20,ge=1,le=100),
    host: str|None=Query(None,max_length=80),keyword: str|None=Query(None,max_length=64),
    db: AsyncSession=Depends(get_db),current_user: User=Depends(require_roles('super_admin'))):
    from ...services.subdomain_visits import HOSTS, list_visits
    from fastapi import HTTPException
    if host and host not in HOSTS:raise HTTPException(422,'不支持的子域名')
    return await list_visits(db,page=page,page_size=page_size,host=host,keyword=keyword)

VISITS_STATS_KEY = "admin:visits:stats"
VISITS_STATS_TTL = settings.VISITS_STATS_CACHE_SECONDS


@router.get("/analytics", summary="页面流量分析（不包含 API 安全日志）")
async def admin_analytics(
    request: Request,
    days: int = Query(default=7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    from ...services.analytics import traffic_analytics
    return await traffic_analytics(db, days, request.url.hostname or "localhost")


@router.get("/login-logs", response_model=AdminLoginLogList, summary="登录日志")
async def admin_login_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    total = (await db.execute(select(func.count()).select_from(LoginLog))).scalar_one()
    result = await db.execute(
        select(LoginLog)
        .order_by(LoginLog.created_time.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return AdminLoginLogList(
        items=[AdminLoginLogItem.model_validate(log) for log in result.scalars().all()],
        total=total,
    )


@router.get("/audit-logs", response_model=AuditLogList, summary="操作审计日志")
async def admin_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    total = (await db.execute(select(func.count()).select_from(AuditLog))).scalar_one()
    result = await db.execute(
        select(AuditLog)
        .order_by(AuditLog.created_time.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return AuditLogList(
        items=[AuditLogItem.model_validate(log) for log in result.scalars().all()],
        total=total,
    )


async def _visit_stats(db: AsyncSession, today_start: datetime) -> VisitStats:
    """一条 SQL 算完全部统计，带进程内 TTL 缓存"""
    cached = cache.get(VISITS_STATS_KEY, VISITS_STATS_TTL)
    if cached is not None:
        return cached

    is_today = VisitLog.created_time >= today_start
    row = (
        await db.execute(
            select(
                func.count(VisitLog.id),
                func.sum(case((is_today, 1), else_=0)),
                func.count(distinct(VisitLog.ip)),
                func.count(distinct(case((is_today, VisitLog.ip), else_=None))),
                func.sum(case((VisitLog.method == "PAGE", 1), else_=0)),
            )
        )
    ).one()

    stats = VisitStats(
        total_visits=int(row[0] or 0),
        today_visits=int(row[1] or 0),
        unique_ips=int(row[2] or 0),
        today_unique_ips=int(row[3] or 0),
        page_views=int(row[4] or 0),
    )
    cache.put(VISITS_STATS_KEY, stats)
    return stats


@router.get("/visits", response_model=VisitLogList, summary="访客访问记录")
async def admin_visits(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=64),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    local = datetime.now(timezone(timedelta(hours=8)))
    today_start = datetime.combine(local.date(), time.min, tzinfo=local.tzinfo).astimezone(timezone.utc)
    stats = await _visit_stats(db, today_start)

    filters = []
    if keyword:
        like = f"%{keyword}%"
        filters.append(or_(VisitLog.ip.ilike(like), VisitLog.path.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(VisitLog).where(*filters))).scalar_one()
    stmt = (
        select(VisitLog, User.username)
        .outerjoin(User, User.uid == VisitLog.uid)
        .where(*filters)
        .order_by(VisitLog.created_time.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    rows = (await db.execute(stmt)).all()

    items = []
    for visit, username in rows:
        item = VisitLogItem.model_validate(visit)
        item.username = username
        items.append(item)

    return VisitLogList(items=items, total=total, stats=stats)
