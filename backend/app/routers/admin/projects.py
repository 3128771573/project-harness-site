"""管理端：作品条目（草稿 / 发布 / 撤回 / 归档）。

内容平台只允许超级管理员维护。写入一律用 version 做乐观锁：UPDATE ... WHERE version = ?
拿不到行就返回 409，让前端保留本地输入并提示刷新，避免两个窗口互相覆盖。
已发布内容不允许改 slug（外部链接与缓存都依赖它）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...models import ProjectEntry, User
from ...schemas import (
    ProjectAdminList,
    ProjectAdminOut,
    ProjectCreate,
    ProjectUpdate,
)
from ...security import ROLE_SUPER_ADMIN
from ...services.audit import record_audit
from ...services.client import client_ip
from ...deps import require_roles

router = APIRouter()

require_superadmin = require_roles(ROLE_SUPER_ADMIN)

EDITABLE_STATUSES = ("draft", "published")
VISIBLE_PUBLIC_STATUSES = ("draft", "published", "archived")


def _out(row: ProjectEntry) -> ProjectAdminOut:
    return ProjectAdminOut.model_validate(row)


async def _load(db: AsyncSession, project_id: str) -> ProjectEntry:
    row = await db.get(ProjectEntry, project_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="作品不存在")
    return row


async def _execute_edit(db: AsyncSession, statement):
    # 唯一约束在 execute 时就可能触发，不能只包住后面的 commit。
    try:
        return await db.execute(statement)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="这个 slug 已被占用，请换一个")


def _audit_fields(payload: ProjectCreate) -> dict:
    return {
        "slug": payload.slug,
        "title": payload.title,
        "tech_stack": list(payload.tech_stack or []),
    }


@router.get("/projects", response_model=ProjectAdminList, summary="作品列表（含草稿与归档）")
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    status_filter: str | None = Query(None, alias="status"),
    keyword: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    if status_filter and status_filter not in VISIBLE_PUBLIC_STATUSES:
        raise HTTPException(status_code=400, detail="状态参数不合法")
    filters = []
    if status_filter:
        filters.append(ProjectEntry.status == status_filter)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        filters.append(or_(ProjectEntry.title.ilike(like), ProjectEntry.slug.ilike(like), ProjectEntry.summary.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(ProjectEntry).where(*filters))).scalar_one()
    rows = (
        (
            await db.execute(
                select(ProjectEntry)
                .where(*filters)
                .order_by(ProjectEntry.pinned.desc(), ProjectEntry.sort_order.asc(), ProjectEntry.updated_at.desc(), ProjectEntry.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return ProjectAdminList(items=[_out(row) for row in rows], total=total, page=page, page_size=page_size)


@router.get("/projects/{project_id}", response_model=ProjectAdminOut, summary="作品详情（含草稿）")
async def get_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    return _out(await _load(db, project_id))


@router.post("/projects", response_model=ProjectAdminOut, status_code=201, summary="新建作品草稿")
async def create_project(
    payload: ProjectCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    row = ProjectEntry(
        slug=payload.slug,
        title=payload.title,
        summary=payload.summary,
        body=payload.body,
        tech_stack=list(payload.tech_stack or []),
        source_url=payload.source_url,
        demo_url=payload.demo_url,
        pinned=payload.pinned,
        sort_order=payload.sort_order,
        status="draft",
        author_uid=current_user.uid,
    )
    db.add(row)
    try:
        await record_audit(
            db,
            actor=current_user,
            action="project.create",
            resource="project_entry",
            detail=f"新建作品草稿 {payload.slug}",
            ip=client_ip(request),
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="这个 slug 已被占用，请换一个")
    await db.refresh(row)
    return _out(row)


@router.put("/projects/{project_id}", response_model=ProjectAdminOut, summary="更新作品（乐观锁）")
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    row = await _load(db, project_id)
    if row.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="已归档的作品不能编辑，请先恢复为草稿")
    if row.published_at is not None and payload.slug != row.slug:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="已发布作品的链接路径不可修改")

    result = await _execute_edit(db,
        update(ProjectEntry)
        .where(
            ProjectEntry.id == project_id,
            ProjectEntry.version == payload.version,
            ProjectEntry.status.in_(EDITABLE_STATUSES),
            or_(ProjectEntry.published_at.is_(None), ProjectEntry.slug == payload.slug),
        )
        .values(
            slug=payload.slug,
            title=payload.title,
            summary=payload.summary,
            body=payload.body,
            tech_stack=list(payload.tech_stack or []),
            source_url=payload.source_url,
            demo_url=payload.demo_url,
            pinned=payload.pinned,
            sort_order=payload.sort_order,
            version=ProjectEntry.version + 1,
            updated_at=func.now(),
        )
    )
    if result.rowcount == 0:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="内容已在其他窗口被修改，请刷新后重试（你的输入还没有丢）",
        )
    await record_audit(
        db,
        actor=current_user,
        action="project.update",
        resource="project_entry",
        detail=f"更新作品 {payload.slug}",
        ip=client_ip(request),
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="这个 slug 已被占用，请换一个")
    await db.refresh(row)
    return _out(row)


async def _transition(
    db: AsyncSession,
    *,
    project_id: str,
    version: int,
    actor: User,
    request: Request,
    action: str,
    from_statuses: tuple[str, ...],
    values: dict,
    detail: str,
) -> ProjectEntry:
    row = await _load(db, project_id)
    result = await db.execute(
        update(ProjectEntry)
        .where(
            ProjectEntry.id == project_id,
            ProjectEntry.version == version,
            ProjectEntry.status.in_(from_statuses),
        )
        .values(version=ProjectEntry.version + 1, updated_at=func.now(), **values)
    )
    if result.rowcount == 0:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="作品状态已变化，请刷新后重试",
        )
    await record_audit(
        db,
        actor=actor,
        action=action,
        resource="project_entry",
        detail=detail,
        ip=client_ip(request),
    )
    await db.commit()
    await db.refresh(row)
    return row


@router.post("/projects/{project_id}/publish", response_model=ProjectAdminOut, summary="发布作品")
async def publish_project(
    project_id: str,
    request: Request,
    version: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    row = await _load(db, project_id)
    if row.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="已归档的作品不能发布，请先恢复为草稿")
    if not (row.title or "").strip() or not (row.summary or "").strip() or not (row.body or "").strip():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="标题、摘要、正文都不能为空，补全后再发布")
    row = await _transition(
        db,
        project_id=project_id,
        version=version,
        actor=current_user,
        request=request,
        action="project.publish",
        from_statuses=EDITABLE_STATUSES,
        values={"status": "published", "published_at": func.coalesce(ProjectEntry.published_at, func.now())},
        detail=f"发布作品 {row.slug}",
    )
    return _out(row)


@router.post("/projects/{project_id}/unpublish", response_model=ProjectAdminOut, summary="撤回为草稿")
async def unpublish_project(
    project_id: str,
    request: Request,
    version: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    row = await _load(db, project_id)
    if row.status != "published":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="只有已发布的作品可以撤回")
    row = await _transition(
        db,
        project_id=project_id,
        version=version,
        actor=current_user,
        request=request,
        action="project.unpublish",
        from_statuses=("published",),
        values={"status": "draft"},
        detail=f"撤回作品 {row.slug}",
    )
    return _out(row)


@router.post("/projects/{project_id}/restore", response_model=ProjectAdminOut, summary="恢复归档为草稿")
async def restore_project(
    project_id: str, request: Request, version: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db), current_user: User = Depends(require_superadmin),
):
    row = await _transition(
        db, project_id=project_id, version=version, actor=current_user, request=request,
        action="project.restore", from_statuses=("archived",), values={"status": "draft"},
        detail=f"恢复作品 {project_id} 为草稿",
    )
    return _out(row)


@router.post("/projects/{project_id}/archive", response_model=ProjectAdminOut, summary="归档作品")
async def archive_project(
    project_id: str,
    request: Request,
    version: int = Query(..., ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_superadmin),
):
    row = await _load(db, project_id)
    if row.status == "archived":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="作品已归档")
    row = await _transition(
        db,
        project_id=project_id,
        version=version,
        actor=current_user,
        request=request,
        action="project.archive",
        from_statuses=EDITABLE_STATUSES,
        values={"status": "archived"},
        detail=f"归档作品 {row.slug}",
    )
    return _out(row)
