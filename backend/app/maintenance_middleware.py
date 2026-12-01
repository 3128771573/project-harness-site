"""API enforcement complements the UI; the owner can always restore service."""
from fastapi.encoders import jsonable_encoder
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from .database import SessionLocal
from .deps import get_current_user, get_optional_user
from .services.maintenance import availability

ALLOWED = {"/api/v1/health", "/api/v1/system/site", "/api/v1/system/availability", "/api/v1/system/status", "/api/v1/system/interactive-gate"}


class MaintenanceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        if path.startswith('/api/v1/lookup/public/'):
            from .services.settings import public_interactions_enabled
            try:
                async with SessionLocal() as feature_db:
                    if not await public_interactions_enabled(feature_db):
                        return JSONResponse(status_code=503, content={'detail': '公开查询和收货确认当前已停用'}, headers={'Cache-Control': 'no-store'})
            except Exception:
                return JSONResponse(status_code=503, content={'detail': '服务暂不可用'}, headers={'Cache-Control': 'no-store'})
        security_action = path in ("/api/v1/user/password", "/api/v1/user/sessions", "/api/v1/user/login-logs") or (path == "/api/v1/user/profile" and request.method == "GET")
        if request.method == "OPTIONS" or security_action or not path.startswith("/api/v1/") or path in ALLOWED or path.startswith(("/api/v1/auth/", "/api/v1/user/security/")):
            return await call_next(request)
        async with SessionLocal() as db:
            auth = request.headers.get("authorization", "")
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth[7:]) if auth.lower().startswith("bearer ") else None
            user = await get_optional_user(credentials, db) if credentials else None
            state = await availability(db, user)
            # Let expired credentials refresh and keep typed revocation warnings intact.
            # A 503 here would otherwise hide the 401 and lock the owner out after token expiry.
            if state["blocked"] and credentials and user is None:
                try:
                    await get_current_user(request, credentials, db)
                except HTTPException as error:
                    return JSONResponse(status_code=error.status_code, content=jsonable_encoder({"detail": error.detail}),
                                        headers={"Cache-Control": "no-store"})
        if state["blocked"]:
            return JSONResponse(status_code=423 if state["scope"] == "account" else 503,
                                content=jsonable_encoder({"detail": {"code": "site_maintenance", "message": state["maintenance"]["title"], "availability": state}}),
                                headers={"Cache-Control": "no-store", "Retry-After": "30"})
        return await call_next(request)
