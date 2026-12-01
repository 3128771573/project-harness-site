"""Request-time windows: no timer job is required to activate or expire a rule."""
from datetime import datetime, timezone
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import or_, select
from ..models import MaintenanceRule


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


class MaintenanceEdit(BaseModel):
    version: int = Field(0, ge=0)
    enabled: bool = False
    title: str = Field("稍作停留，我们很快回来。", min_length=1, max_length=80)
    reason: str = Field("网站正在更新与维护，感谢理解。", min_length=1, max_length=1000)
    action: str = "page"
    redirect_url: str | None = Field(None, max_length=1000)
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @field_validator("title", "reason")
    @classmethod
    def clean_text(cls, value):
        value = value.strip()
        if not value or any(ord(c) < 32 and c not in "\n\t" for c in value):
            raise ValueError("请输入有效的说明文字")
        return value

    @field_validator("starts_at", "ends_at")
    @classmethod
    def aware(cls, value):
        if value and value.tzinfo is None:
            raise ValueError("维护时间必须包含时区")
        return value.astimezone(timezone.utc) if value else None

    @model_validator(mode="after")
    def validate_window(self):
        if self.action not in ("page", "redirect"):
            raise ValueError("请选择维护页或跳转提示")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("结束时间必须晚于开始时间")
        if self.enabled and self.ends_at and self.ends_at <= datetime.now(timezone.utc):
            raise ValueError("不能启用已经结束的维护")
        url = (self.redirect_url or "").strip()
        if self.action == "redirect":
            parts = urlsplit(url)
            if url not in ("/status", "/docs", "/privacy") and not (
                parts.scheme == "https" and parts.hostname and not parts.username and not parts.password
                and not any(ord(c) < 33 or c in "\\" for c in url)
            ):
                raise ValueError("跳转仅支持 /status、/docs、/privacy 或完整 HTTPS 地址")
            self.redirect_url = url
        else:
            self.redirect_url = None
        return self


def out(row, now=None):
    now = now or datetime.now(timezone.utc)
    start, end = utc(row.starts_at), utc(row.ends_at)
    state = "disabled" if not row.enabled else "scheduled" if start and start > now else "expired" if end and end <= now else "active"
    return {"key": row.key, "target_uid": row.target_uid, "enabled": row.enabled, "title": row.title,
            "reason": row.reason, "action": row.action, "redirect_url": row.redirect_url,
            "starts_at": start, "ends_at": end, "version": row.version, "state": state,
            "automatic": row.key == "deployment"}


async def availability(db, user=None):
    now = datetime.now(timezone.utc)
    targets = [MaintenanceRule.key.in_(("site", "deployment"))]
    if user:
        targets.append(MaintenanceRule.target_uid == user.uid)
    rows = (await db.execute(select(MaintenanceRule).where(MaintenanceRule.enabled.is_(True), or_(*targets)))).scalars().all()
    values = [out(r, now) for r in rows]
    active = sorted((r for r in values if r["state"] == "active"), key=lambda r: (r["target_uid"] is None, r["key"] != "deployment"))
    selected = active[0] if active else None
    superadmin = bool(user and user.role and user.role.name == "super_admin")
    changes = [d for r in values for d in (r["starts_at"], r["ends_at"]) if d and d > now]
    public = None if not selected else {k: selected[k] for k in ("title", "reason", "action", "redirect_url", "starts_at", "ends_at", "automatic")}
    return {"server_time": now, "blocked": bool(selected and not superadmin), "bypassed": bool(selected and superadmin),
            "scope": "account" if selected and selected["target_uid"] else "site", "maintenance": public,
            "next_change_at": min(changes) if changes else None}
