"""系统公共接口：页面访问上报、访客统计"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..config import settings
from ..deps import get_optional_user
from ..models import User
from ..services.visitlog import parse_client, record_visit

router = APIRouter(prefix="/system", tags=["system"])


class VisitReport(BaseModel):
    path: str = Field(max_length=255)
    referer: str | None = Field(default=None, max_length=512)

    @field_validator("path")
    @classmethod
    def plain_path(cls, value: str) -> str:
        if not value.startswith("/") or value.startswith("//") or any(c in value for c in "?#\\") or any(ord(c) < 32 for c in value):
            raise ValueError("仅接受页面路径，不包含查询参数或片段")
        return value


@router.post("/visit", status_code=status.HTTP_204_NO_CONTENT, summary="上报页面访问（前端路由切换时调用）")
async def report_visit(
    payload: VisitReport,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not settings.VISIT_LOG_ENABLED:
        return None
    ip, ua = parse_client(request)
    await record_visit(
        db,
        path=payload.path,
        method="PAGE",
        ip=ip,
        user_agent=ua,
        uid=current_user.uid if current_user else None,
        referer=payload.referer,
    )
    await db.commit()
    return None


@router.get("/site", summary="公开站点信息")
async def site_info(response: Response, db: AsyncSession = Depends(get_db)):
    from ..services.settings import public_interactions_enabled, public_settings
    response.headers['Cache-Control'] = 'no-store'
    return {**(await public_settings(db)), "log_retention": settings.log_retention,
            "public_interactions_enabled": await public_interactions_enabled(db)}


@router.get('/interactive-gate', include_in_schema=False)
async def interactive_gate(db: AsyncSession = Depends(get_db)):
    from ..services.settings import public_interactions_enabled
    if not await public_interactions_enabled(db):
        raise HTTPException(status_code=403, detail='此功能当前已停用')
    return Response(status_code=204, headers={'Cache-Control': 'no-store'})


@router.get("/announcements", summary="当前有效的首页公告（最多三条）")
async def site_announcements(db: AsyncSession = Depends(get_db)):
    from ..services.announcements import public_announcements
    return await public_announcements(db)
