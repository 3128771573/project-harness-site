from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..deps import get_optional_user, require_roles
from ..models import MaintenanceRule, User
from ..services.maintenance import MaintenanceEdit, availability, out
from ..services.audit import record_audit
from ..services.client import client_ip

router = APIRouter(tags=["maintenance"])
owner = require_roles("super_admin")


@router.get("/system/status")
async def public_status(response: Response, db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    from ..services.public_status import payload
    return await payload(db)


@router.get("/system/availability")
async def public_availability(response: Response, db: AsyncSession = Depends(get_db), user=Depends(get_optional_user)):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Vary"] = "Authorization"
    return await availability(db, user)


@router.get("/admin/maintenance")
async def list_rules(db: AsyncSession = Depends(get_db), actor=Depends(owner)):
    rows = (await db.execute(select(MaintenanceRule).order_by(MaintenanceRule.updated_at.desc()))).scalars().all()
    users = (await db.execute(select(User.uid, User.username))).all()
    names = dict(users)
    return {"items": [{**out(r), "username": names.get(r.target_uid)} for r in rows], "server_time": datetime.now(timezone.utc)}


@router.put("/admin/maintenance/{key}")
async def save_rule(key: str, data: MaintenanceEdit, request: Request, db: AsyncSession = Depends(get_db), actor=Depends(owner)):
    uid = None
    if key not in ("site", "deployment"):
        if not key.startswith("user:") or len(key) != 41:
            raise HTTPException(422, "维护范围无效")
        uid = key[5:]
        target = await db.get(User, uid)
        if not target:
            raise HTTPException(404, "账号不存在")
        if target.role and target.role.name == "super_admin":
            raise HTTPException(409, "超级管理员保留恢复入口，不可设为受限账号")
    row = await db.get(MaintenanceRule, key)
    values = data.model_dump(exclude={"version"})
    if key == "deployment" and data.enabled:
        raise HTTPException(409, "更新维护由发布流程开启；此处可手动解除异常遗留的更新维护")
    if row:
        result = await db.execute(update(MaintenanceRule).where(MaintenanceRule.key == key, MaintenanceRule.version == data.version)
                                  .values(**values, version=MaintenanceRule.version + 1, updated_at=func.now()))
        if result.rowcount != 1:
            await db.rollback()
            raise HTTPException(409, "维护设置已被修改，请重新加载；当前输入保留")
    else:
        if data.version != 0:
            raise HTTPException(409, "维护设置已变化，请重新加载")
        row = MaintenanceRule(key=key, target_uid=uid, **values)
        db.add(row)
        # Serialize first insert against another admin tab; turn unique conflicts into a useful 409.
        from sqlalchemy.exc import IntegrityError
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(409, "维护设置已在其他窗口创建，请重新加载")
    await record_audit(db, actor=actor, action="maintenance.save", resource="maintenance", target_uid=uid,
                       detail=f"{key}: {'enabled' if data.enabled else 'disabled'}; {data.title}", ip=client_ip(request))
    await db.commit()
    await db.refresh(row)
    return out(row)
