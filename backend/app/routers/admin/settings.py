"""管理员：站点信息（公开字段）读写"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...models import User
from ...schemas import SystemSettingsOut, SystemSettingsUpdate
from ...security import ROLE_SUPER_ADMIN
from ...services import settings as settings_svc
from ...services.audit import record_audit
from ...services.client import client_ip
from ._common import require_admin

router = APIRouter()


class PublicInteractionsUpdate(BaseModel):
    enabled: bool


@router.get('/features/public-interactions')
async def get_public_interactions(db: AsyncSession = Depends(get_db), current_user: User = Depends(require_admin)):
    if current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail='只有超级管理员可以管理公开功能')
    return {'enabled': await settings_svc.public_interactions_enabled(db)}


@router.put('/features/public-interactions')
async def update_public_interactions(payload: PublicInteractionsUpdate, request: Request,
                                     db: AsyncSession = Depends(get_db), current_user: User = Depends(require_admin)):
    if current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail='只有超级管理员可以管理公开功能')
    await settings_svc.set_setting(db, 'features.public_interactions', 'on' if payload.enabled else 'off')
    await record_audit(db, actor=current_user, action='features.public_interactions.update',
                       resource='settings', detail='公开交互功能已启用' if payload.enabled else '公开交互功能已停用', ip=client_ip(request))
    await db.commit()
    return {'enabled': payload.enabled}


@router.get("/settings", response_model=SystemSettingsOut, summary="读取全局设置")
async def get_system_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return SystemSettingsOut(**(await settings_svc.public_settings(db)))


@router.put("/settings", response_model=SystemSettingsOut, summary="更新站点信息")
async def update_system_settings(
    payload: SystemSettingsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="只有超级管理员可以修改站点信息")

    for field, value in payload.model_dump(exclude_unset=True).items():
        await settings_svc.set_setting(db, f"site.{field}", (value or "").strip())
    await record_audit(
        db,
        actor=current_user,
        action="settings.update",
        resource="settings",
        detail="更新站点信息",
        ip=client_ip(request),
    )
    await db.commit()
    return SystemSettingsOut(**(await settings_svc.public_settings(db)))
