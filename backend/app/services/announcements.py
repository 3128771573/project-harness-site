"""公告输入、公开投影和状态；正文仅为纯文本，无 HTML 或脚本。"""
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Announcement


def utc(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


class AnnouncementContent(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=1200)
    kind: Literal["notice", "update", "maintenance"] = "notice"
    pinned: bool = False
    link_label: str = Field(default="", max_length=24)
    link_url: str = Field(default="", max_length=500)
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @field_validator("title", "body", "link_label", "link_url")
    @classmethod
    def control_characters(cls, value):
        if any(ord(c) < 32 and c not in "\n\t" for c in value) or "\x7f" in value:
            raise ValueError("内容包含无效控制字符")
        return value

    @field_validator("starts_at", "ends_at")
    @classmethod
    def aware_time(cls, value):
        if value and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("时间必须包含时区")
        return value.astimezone(timezone.utc) if value else value

    @field_validator("link_url")
    @classmethod
    def safe_link(cls, value):
        if not value:
            return ""
        if any(c.isspace() for c in value) or "\\" in value or any(c in value.lower() for c in ("%0d", "%0a", "%5c")):
            raise ValueError("请填写安全的站内路径或 HTTPS 链接")
        try:
            parts = urlsplit(value)
            if parts.username or parts.password:
                raise ValueError()
            if value.startswith("/") and not value.startswith("//") and not parts.scheme and not parts.netloc:
                return value
            if parts.scheme == "https" and parts.hostname and parts.port in (None, 443):
                return value
        except ValueError:
            pass
        raise ValueError("仅支持站内路径或 HTTPS 链接，不允许账号信息")

    @model_validator(mode="after")
    def content_pair(self):
        if bool(self.link_url) != bool(self.link_label):
            raise ValueError("链接地址与按钮文字需要一起填写")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("结束时间必须晚于开始时间")
        return self


class AnnouncementEdit(AnnouncementContent):
    version: int = Field(ge=1)


def state_of(row: Announcement, now: datetime | None = None):
    now = now or datetime.now(timezone.utc)
    if row.archived:
        return "archived"
    if row.published is None:
        return "draft"
    if row.ends_at and utc(row.ends_at) <= now:
        return "expired"
    if row.starts_at and utc(row.starts_at) > now:
        return "scheduled"
    return "live"


def admin_out(row: Announcement):
    return {"id": row.id, "draft": row.draft, "published": row.published,
            "state": state_of(row), "version": row.version,
            "has_changes": row.published is not None and row.draft != row.published,
            "published_revision": row.published_revision, "published_at": row.published_at,
            "created_at": row.created_at, "updated_at": row.updated_at}


async def public_announcements(db: AsyncSession):
    now = datetime.now(timezone.utc)
    base = and_(Announcement.archived.is_(False), Announcement.published.is_not(None))
    active = and_(base, or_(Announcement.starts_at.is_(None), Announcement.starts_at <= now),
                  or_(Announcement.ends_at.is_(None), Announcement.ends_at > now))
    rows = (await db.execute(select(Announcement).where(active).order_by(
        Announcement.pinned.desc(), Announcement.published_at.desc(), Announcement.id).limit(3))).scalars()
    items = [{"id": r.id, "revision": r.published_revision, **r.published} for r in rows]
    boundary = (await db.execute(select(
        func.min(case((Announcement.starts_at > now, Announcement.starts_at))),
        func.min(case((Announcement.ends_at > now, Announcement.ends_at))),
    ).where(base))).one()
    next_change = min((utc(t) for t in boundary if t), default=None)
    return {"items": items, "server_time": now, "next_change_at": next_change}
