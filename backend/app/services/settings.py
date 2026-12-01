"""站点配置；仅公开允许对外展示的字段。"""
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AppSetting

SITE_DEFAULTS = {
    "site_name": "Harness",
    "site_description": "个人自用网站，用于个人资料整理与日常使用。",
    "icp_number": "",
    "police_record_number": "",
    "police_record_icon": "",
    "operator_name": "",
    "contact_email": "",
    "github_url": "",
    "accent_color": "",
    "home_background": "",
}


async def get_setting(db: AsyncSession, key: str, default: str = "") -> str:
    row = await db.get(AppSetting, key)
    return row.value if row is not None and row.value is not None else default


async def set_setting(db: AsyncSession, key: str, value: str):
    """写入配置（不 commit，由调用方提交，便于与审计同事务）"""
    row = await db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value
    await db.flush()


async def public_settings(db: AsyncSession) -> dict:
    return {key: await get_setting(db, f"site.{key}", default) for key, default in SITE_DEFAULTS.items()}


async def public_interactions_enabled(db: AsyncSession) -> bool:
    """Missing or unrecognized settings are closed by default."""
    return await get_setting(db, "features.public_interactions", "off") == "on"
