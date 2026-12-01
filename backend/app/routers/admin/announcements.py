"""管理员可读，超级管理员可编辑发布；所有写入带版本校验与同事务审计。"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...deps import require_roles
from ...models import Announcement, User
from ...security import ROLE_SUPER_ADMIN
from ...services.announcements import AnnouncementContent, AnnouncementEdit, admin_out
from ...services.audit import record_audit
from ...services.client import client_ip
from ._common import require_admin

router = APIRouter()
require_owner = require_roles(ROLE_SUPER_ADMIN)


async def load(db, item_id):
    row = await db.get(Announcement, item_id)
    if row is None:
        raise HTTPException(404, "公告不存在")
    return row


async def commit_edit(db, row, version, values, actor, request, action):
    result = await db.execute(update(Announcement).where(Announcement.id == row.id, Announcement.version == version)
                              .values(**values, version=Announcement.version + 1, updated_at=func.now()))
    if result.rowcount != 1:
        await db.rollback()
        raise HTTPException(409, "公告已在其他窗口修改，请重新加载；当前输入仍保留")
    await record_audit(db, actor=actor, action=f"announcement.{action}", resource="announcement",
                       detail=f"{action}: {row.id}", ip=client_ip(request))
    await db.commit()
    await db.refresh(row)
    return admin_out(row)


@router.get("/announcements")
async def list_announcements(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=50),
                             q: str = Query("", max_length=80), archived: bool = False,
                             db: AsyncSession = Depends(get_db), actor: User = Depends(require_admin)):
    query = select(Announcement).where(Announcement.archived == archived)
    if q.strip():
        query = query.where(Announcement.draft["title"].as_string().icontains(q.strip(), autoescape=True))
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows = (await db.execute(query.order_by(Announcement.updated_at.desc(), Announcement.id)
                            .offset((page - 1) * page_size).limit(page_size))).scalars()
    return {"items": [admin_out(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.post("/announcements", status_code=201)
async def create_announcement(payload: AnnouncementContent, request: Request, db: AsyncSession = Depends(get_db),
                              actor: User = Depends(require_owner)):
    row = Announcement(draft=payload.model_dump(mode="json"))
    db.add(row)
    await db.flush()
    await record_audit(db, actor=actor, action="announcement.create", resource="announcement",
                       detail=f"新建公告 {row.id}", ip=client_ip(request))
    await db.commit()
    await db.refresh(row)
    return admin_out(row)


@router.get("/announcements/{item_id}")
async def get_announcement(item_id: str, db: AsyncSession = Depends(get_db), actor: User = Depends(require_admin)):
    return admin_out(await load(db, item_id))


@router.put("/announcements/{item_id}")
async def edit_announcement(item_id: str, payload: AnnouncementEdit, request: Request,
                            db: AsyncSession = Depends(get_db), actor: User = Depends(require_owner)):
    row = await load(db, item_id)
    if row.archived:
        raise HTTPException(409, "请先恢复已归档公告")
    return await commit_edit(db, row, payload.version,
                             {"draft": payload.model_dump(mode="json", exclude={"version"})}, actor, request, "save")


@router.post("/announcements/{item_id}/{action}")
async def transition_announcement(item_id: str, action: str, request: Request, version: int = Query(..., ge=1),
                                  db: AsyncSession = Depends(get_db), actor: User = Depends(require_owner)):
    row = await load(db, item_id)
    now = datetime.now(timezone.utc)
    if action == "publish":
        if row.archived:
            raise HTTPException(409, "请先恢复已归档公告")
        content = AnnouncementContent.model_validate(row.draft)
        if content.ends_at and content.ends_at <= now:
            raise HTTPException(409, "结束时间已过，请修改草稿后再发布")
        values = {"published": content.model_dump(mode="json"), "published_revision": version + 1,
                  "pinned": content.pinned, "starts_at": content.starts_at, "ends_at": content.ends_at,
                  "published_at": now}
    elif action == "withdraw":
        if row.published is None:
            raise HTTPException(409, "公告尚未发布")
        values = {"published": None, "starts_at": None, "ends_at": None, "pinned": False}
    elif action == "archive":
        if row.archived:
            raise HTTPException(409, "公告已经归档")
        values = {"archived": True, "published": None, "starts_at": None, "ends_at": None, "pinned": False}
    elif action == "restore":
        if not row.archived:
            raise HTTPException(409, "公告无需恢复")
        values = {"archived": False}
    else:
        raise HTTPException(404, "未知公告操作")
    return await commit_edit(db, row, version, values, actor, request, action)
