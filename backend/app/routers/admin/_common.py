"""admin 路由共用的依赖与转换函数"""
from fastapi import HTTPException

from ...deps import require_roles
from ...models import User
from ...schemas import UserAdminOut
from ...security import ROLE_ADMIN, ROLE_SUPER_ADMIN

# 依赖：仅 admin / super_admin 可访问
require_admin = require_roles(ROLE_ADMIN, ROLE_SUPER_ADMIN)


def to_admin_out(user: User) -> UserAdminOut:
    return UserAdminOut(
        uid=user.uid,
        username=user.username,
        email=user.email,
        role=user.role.name if user.role else None,
        is_active=user.is_active,
        created_time=user.created_time,
    )


def can_manage(actor: User, target: User) -> None:
    """admin 不能管理 admin/super_admin，只有 super_admin 可以"""
    if (
        target.role
        and target.role.name in (ROLE_ADMIN, ROLE_SUPER_ADMIN)
        and actor.role.name != ROLE_SUPER_ADMIN
    ):
        raise HTTPException(status_code=403, detail="只有超级管理员可以管理管理员账号")
