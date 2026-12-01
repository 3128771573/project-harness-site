import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .config import settings
from .database import SessionLocal, engine
from .errors import validation_error_handler
from .middleware import VisitLogMiddleware
from .models import Base, Role
from . import subdomain_models  # noqa: F401; register the separate edge log table
from . import code_models  # noqa: F401; independent code library tables
from .routers import code
from .routers import admin, auth, content, maintenance, mfa, orders, passkeys, security, session_security, system, user
from .security import ROLE_ADMIN, ROLE_SUPER_ADMIN, ROLE_USER
from .services.cleanup import cleanup_loop
from .services.permissions import seed_permissions

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("harness")

VERSION = "0.25.0"


async def seed_roles():
    """启动时确保基础角色存在"""
    async with SessionLocal() as db:
        for name in (ROLE_USER, ROLE_ADMIN, ROLE_SUPER_ADMIN):
            result = await db.execute(select(Role).where(Role.name == name))
            if result.scalar_one_or_none() is None:
                db.add(Role(name=name))
        await db.flush()
        await seed_permissions(db)
        await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_roles()
    from .bootstrap import ensure_superadmin

    async with SessionLocal() as db:
        await ensure_superadmin(db)

    # 后台清理协程：按保留期回收访问/登录/审计日志
    cleanup_task = asyncio.create_task(cleanup_loop(), name="harness-log-cleanup")
    from .services.public_status import status_loop
    status_task = asyncio.create_task(status_loop(), name="harness-status-sampling")
    logger.info(
        "startup complete: version=%s page_analysis=%s retention(page/api/login/audit)=%s/%s/%s/%s 天",
        VERSION,
        "on" if settings.VISIT_LOG_ENABLED else "off",
        settings.log_retention["page_days"],
        settings.log_retention["security_days"],
        settings.log_retention["login_days"],
        settings.log_retention["audit_days"],
    )
    try:
        yield
    finally:
        cleanup_task.cancel()
        status_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task
        with suppress(asyncio.CancelledError):
            await status_task
        await engine.dispose()


app = FastAPI(
    title="Project Harness API",
    version=VERSION,
    lifespan=lifespan,
    docs_url=None, redoc_url=None, openapi_url=None,
)

# 校验错误 → 友好中文提示
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 访问记录中间件（最后添加 = 最外层）
from .maintenance_middleware import MaintenanceMiddleware
app.add_middleware(MaintenanceMiddleware)
app.add_middleware(VisitLogMiddleware)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(mfa.router, prefix="/api/v1")
app.include_router(passkeys.router, prefix="/api/v1")
app.include_router(user.router, prefix="/api/v1")
app.include_router(security.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(system.router, prefix="/api/v1")
app.include_router(content.router, prefix="/api/v1")
app.include_router(session_security.router, prefix="/api/v1")
app.include_router(maintenance.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(code.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["system"])
async def health():
    return {"status": "ok", "service": "harness-backend", "version": VERSION}
