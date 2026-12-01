"""访客访问记录服务"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import VisitLog
from .client import parse_client, parse_device, sanitize_referer

__all__ = ["parse_client", "record_visit"]


async def record_visit(
    db: AsyncSession,
    *,
    path: str,
    method: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    uid: str | None = None,
    referer: str | None = None,
    status_code: int | None = None,
):
    """记录一次访问（referer 只保留来源站点与路径，丢掉查询串等可能含隐私的部分）"""
    db.add(
        VisitLog(
            id=str(uuid.uuid4()),
            path=path[:255],
            method=method[:10] if method else None,
            ip=ip,
            user_agent=user_agent[:512] if user_agent else None,
            device=parse_device(user_agent),
            uid=uid,
            referer=sanitize_referer(referer),
            status_code=status_code,
        )
    )
