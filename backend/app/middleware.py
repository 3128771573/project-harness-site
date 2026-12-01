"""访问记录中间件：记录每个 API 请求（IP/UA/路径/用户/状态码）。

关键设计：写入放到响应发出之后的 BackgroundTask 里。
Starlette 会在 response body 发送完毕后执行 background，因此
数据库写入不再占用请求的响应时间（原来是 await call_next 之后同步写库，
等于每个 API 请求都被额外一次 INSERT+COMMIT 拖慢）。

背景任务失败记录告警；VISIT_LOG_ENABLED 仅控制可选页面分析。
"""
import logging

from fastapi import Request
from starlette.background import BackgroundTasks
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from .config import settings
from .database import SessionLocal
from .security import decode_token
from .services.visitlog import parse_client, record_visit

logger = logging.getLogger("harness.visitlog")

# 不记录的路径（健康检查等噪音）
_SKIP_PREFIXES = ("/api/v1/health",)
_SKIP_EXACT = ("/api/v1/system/visit", "/api/v1/system/status", "/api/v1/system/availability")


async def _persist_visit(payload: dict) -> None:
    """在响应发出后落库，独立 session，异常只记日志"""
    try:
        async with SessionLocal() as db:
            await record_visit(db, **payload)
            await db.commit()
    except Exception:  # noqa: BLE001 记录失败不影响业务
        logger.warning("安全运行记录写入失败", exc_info=True)


class VisitLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)
        if any(path.startswith(p) for p in _SKIP_PREFIXES) or path in _SKIP_EXACT:
            return await call_next(request)

        # 解析 token 中的 uid（不强制登录）
        uid = None
        auth = request.headers.get("authorization")
        if auth and auth.lower().startswith("bearer "):
            payload = decode_token(auth[7:])
            if payload and payload.get("type") == "access":
                uid = payload.get("sub")

        ip, ua = parse_client(request)
        payload = {
            "path": path,
            "method": request.method,
            "ip": ip,
            "user_agent": ua,
            "uid": uid,
            "referer": request.headers.get("referer"),
        }

        response: Response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        payload["status_code"] = response.status_code
        tasks = BackgroundTasks()
        if response.background is not None:
            tasks.add_task(response.background)
        tasks.add_task(_persist_visit, payload)
        response.background = tasks
        return response
