"""Catalog the role boundaries already enforced by the API."""
from sqlalchemy import select

from ..models import Permission, Role, role_permissions

CATALOG = {
    "account:self": ("使用个人空间、编辑个人资料及管理自己的登录设备", ("user", "admin", "super_admin")),
    "admin:access": ("使用基础后台，管理普通账号及查看日常运行记录", ("admin", "super_admin")),
    "site:manage": ("管理站点设置、发布内容及管理权限", ("super_admin",)),
    "records:manage": ("使用订单管理工作台", ("super_admin",)),
}


async def seed_permissions(db):
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    await db.execute(insert(Permission).values([
        {"code": code, "description": caption} for code, (caption, _) in CATALOG.items()
    ]).on_conflict_do_nothing(index_elements=[Permission.code]))
    ids = dict((await db.execute(select(Permission.code, Permission.id).where(Permission.code.in_(CATALOG)))).all())
    roles = dict((await db.execute(select(Role.name, Role.id))).all())
    links = [{"role_id": roles[name], "permission_id": ids[code]} for code, (_, names) in CATALOG.items() for name in names]
    await db.execute(insert(role_permissions).values(links).on_conflict_do_nothing())
