"""管理员后台路由。

原来 485 行的 routers/admin.py 按领域拆成 5 个模块，统一在 /admin 下注册：
- system.py   平台统计 / 系统监控 / 角色列表
- users.py    账号创建、列表、启停、角色、重置密码
- tokens.py   会话（refresh token）查看与吊销
- logs.py     登录日志 / 审计日志 / 访问记录
- settings.py 站点信息读写
- projects.py 作品条目（草稿 / 发布 / 撤回 / 归档）

注：这里显式 re-export monitor，便于测试通过 app.routers.admin.monitor
直接 monkeypatch（monitor 是模块对象，patch 会作用于 services.monitor 本身）。
"""
from fastapi import APIRouter

from ...services import monitor  # noqa: F401

from . import announcements, appearance, logs, projects, settings, system, tokens, users
from . import code

router = APIRouter(prefix="/admin", tags=["admin"])
router.include_router(system.router)
router.include_router(users.router)
router.include_router(tokens.router)
router.include_router(logs.router)
router.include_router(settings.router)
router.include_router(projects.router)
router.include_router(announcements.router)
router.include_router(appearance.router)
router.include_router(code.router)

__all__ = ["router", "monitor"]
