"""公开内容接口：作品展示。

只暴露 status=published 且已到发布时间的内容；草稿 / 归档 / 未到时间一律 404，
避免通过枚举 slug 拿到未发布内容。
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import ProjectEntry
from ..schemas import ProjectCardOut, ProjectDetailOut, ProjectListOut

router = APIRouter(prefix="/content", tags=["content"])


def _visible_clause():
    return (
        ProjectEntry.status == "published",
        ProjectEntry.published_at.is_not(None),
        ProjectEntry.published_at <= func.now(),
    )


def _card(row: ProjectEntry) -> ProjectCardOut:
    return ProjectCardOut(
        slug=row.slug,
        title=row.title,
        summary=row.summary,
        tech_stack=list(row.tech_stack or []),
        cover_path=row.cover_path,
        pinned=row.pinned,
        published_at=row.published_at,
        updated_at=row.updated_at,
    )


@router.get("/projects", response_model=ProjectListOut)
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=24),
    db: AsyncSession = Depends(get_db),
):
    clause = _visible_clause()
    total = (await db.execute(select(func.count()).select_from(ProjectEntry).where(*clause))).scalar_one()
    rows = (
        (
            await db.execute(
                select(ProjectEntry)
                .where(*clause)
                .order_by(
                    ProjectEntry.pinned.desc(),
                    ProjectEntry.sort_order.asc(),
                    ProjectEntry.published_at.desc(),
                    ProjectEntry.id.asc(),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return ProjectListOut(items=[_card(row) for row in rows], total=total, page=page, page_size=page_size)


@router.get("/projects/{slug}", response_model=ProjectDetailOut)
async def get_project(slug: str, db: AsyncSession = Depends(get_db)):
    row = (
        await db.execute(select(ProjectEntry).where(ProjectEntry.slug == slug, *_visible_clause()))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="作品不存在")
    return ProjectDetailOut(
        **_card(row).model_dump(),
        body=row.body,
        source_url=row.source_url,
        demo_url=row.demo_url,
    )
