"""个人登录策略/会话，以及仅超管可用的在线态、按 IP 下线和安全审计。"""
import json
from datetime import timedelta
from ipaddress import ip_address

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, distinct, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import AccountSession, AuditLog, SecurityPreference, User
from ..security import ROLE_SUPER_ADMIN, verify_password
from ..services import sessions as svc
from ..services.audit import record_audit
from ..services.client import client_ip
from ..services.geolocation import lookup, status as geo_status

router = APIRouter(tags=["session-security"])
owner = require_roles(ROLE_SUPER_ADMIN)


class PreferenceChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    single_session: bool
    password: str = Field(min_length=1, max_length=128)


class RevokeReason(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=200)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value):
        if not value.strip():
            raise ValueError("请填写操作原因")
        return value.strip()


class RevokeIP(RevokeReason):
    # Never trim or normalize passwords, even though the reason is trimmed.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    ip: str = Field(max_length=45)
    password: str = Field(min_length=1, max_length=128)
    include_current: bool = False


async def check_reauth_limit(db, user):
    recent = svc.now() - timedelta(minutes=15)
    failures = (await db.execute(select(func.count()).select_from(AuditLog).where(
        AuditLog.actor_uid == user.uid, AuditLog.action == "security.reauth_failed", AuditLog.created_time >= recent))).scalar_one()
    if failures >= 5:
        raise HTTPException(429, "安全验证尝试过多，请 15 分钟后再试", headers={"Retry-After": "900"})


async def confirm_password(db, user, password, request):
    await check_reauth_limit(db, user)
    if len(password.encode()) > 72 or not verify_password(password, user.password_hash):
        await record_audit(db, actor=user, action="security.reauth_failed", resource="account_session",
                           detail="敏感操作密码验证失败", ip=client_ip(request), success=False)
        await db.commit()
        raise HTTPException(400, "当前密码不正确")


@router.get("/user/security/preferences")
async def preferences(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    setting = await db.get(SecurityPreference, user.uid)
    return {"single_session": bool(setting and setting.single_session), "current_session": request.state.session_id,
            "online_window_seconds": 300, "geo": geo_status()}


@router.put("/user/security/preferences")
async def change_preferences(payload: PreferenceChange, request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await confirm_password(db, user, payload.password, request)
    await svc.lock_user(db, user.uid)
    # Recheck after acquiring the lock: another login may have ended this session while waiting.
    current = await db.get(AccountSession, request.state.session_id, populate_existing=True)
    if current.revoked_at is not None:
        raise HTTPException(409, "当前会话已结束，请重新登录")
    setting = await db.get(SecurityPreference, user.uid)
    if setting is None:
        setting = SecurityPreference(uid=user.uid)
        db.add(setting)
    setting.single_session = payload.single_session
    revoked = 0
    if payload.single_session:
        revoked = await svc.revoke(db, and_(AccountSession.uid == user.uid, AccountSession.id != current.id),
                                   "single_session_enabled", user, request)
    await svc.audit(db, user, "security.preference", {"single_session": payload.single_session, "revoked": revoked}, request)
    await db.commit()
    return {"single_session": setting.single_session, "revoked": revoked}


@router.get("/user/security/sessions")
async def my_sessions(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (await db.execute(select(AccountSession).where(AccountSession.uid == user.uid)
                            .order_by(AccountSession.created_at.desc()).limit(50))).scalars()
    return {"items": [svc.session_out(r, request.state.session_id) for r in rows], "server_time": svc.now()}


@router.post("/user/security/sessions/{session_id}/revoke")
async def revoke_my_session(session_id: str, payload: RevokeReason, request: Request,
                            db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    target = await db.get(AccountSession, session_id)
    if target is None or target.uid != user.uid:
        raise HTTPException(404, "会话不存在")
    count = await svc.revoke(db, and_(AccountSession.id == session_id, AccountSession.uid == user.uid),
                             "self_revoke", user, request, {"note": payload.reason})
    await db.commit()
    return {"revoked": count, "current_ended": session_id == request.state.session_id}


@router.post("/user/security/heartbeat")
async def heartbeat(request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    at = svc.now()
    current = await db.get(AccountSession, request.state.session_id)
    ip = client_ip(request)
    if svc.utc(current.last_seen_at) <= at - timedelta(seconds=25) or current.last_ip != ip:
        location = lookup(ip)
        changed = current.last_ip != ip
        result = await db.execute(update(AccountSession).where(AccountSession.id == current.id, AccountSession.revoked_at.is_(None))
                                  .values(last_seen_at=at, last_ip=ip, last_location=location))
        if changed and result.rowcount:
            await svc.audit(db, user, "session.network_changed", {"session": current.id, "ip": ip, "location": location}, request)
        await db.commit()
    return {"server_time": at, "current_session": current.id}


@router.get("/user/security/events")
async def my_events(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (await db.execute(select(AuditLog).where(or_(AuditLog.target_uid == user.uid, AuditLog.actor_uid == user.uid),
        or_(AuditLog.action.startswith("session."), AuditLog.action.startswith("security.")))
        .order_by(AuditLog.created_time.desc()).limit(50))).scalars()
    return {"items": [event_out(r) for r in rows]}


def event_out(row):
    try:
        context = json.loads(row.detail or "{}")
    except (ValueError, TypeError):
        context = {"note": row.detail}
    return {"id": row.id, "action": row.action, "actor": row.actor_name, "uid": row.target_uid,
            "ip": row.ip, "context": context, "success": row.success, "created_at": row.created_time}


@router.get("/admin/sessions")
async def admin_sessions(request: Request, q: str = Query("", max_length=80), ip: str = Query("", max_length=45),
                          include_inactive: bool = False, online_only: bool = False, page: int = Query(1, ge=1),
                          db: AsyncSession = Depends(get_db), user: User = Depends(owner)):
    at = svc.now()
    valid = and_(AccountSession.revoked_at.is_(None), AccountSession.expires_at > at, User.is_active.is_(True))
    online = and_(valid, AccountSession.last_seen_at >= at - timedelta(minutes=5))
    join = select(AccountSession, User.username).join(User, User.uid == AccountSession.uid)
    if not include_inactive:
        join = join.where(valid)
    if online_only:
        join = join.where(online)
    if q.strip():
        join = join.where(or_(User.username.icontains(q.strip(), autoescape=True), AccountSession.ip.icontains(q.strip(), autoescape=True), AccountSession.last_ip.icontains(q.strip(), autoescape=True)))
    if ip:
        try:
            normalized = str(ip_address(ip))
        except ValueError:
            raise HTTPException(422, "IP 地址格式不正确")
        join = join.where(or_(AccountSession.ip == normalized, AccountSession.last_ip == normalized))
    total = (await db.execute(select(func.count()).select_from(join.subquery()))).scalar_one()
    rows = (await db.execute(join.order_by(AccountSession.last_seen_at.desc(), AccountSession.id).offset((page - 1) * 20).limit(20))).all()
    summary = (await db.execute(select(func.count(distinct(AccountSession.uid)).filter(online),
        func.count(AccountSession.id).filter(online), func.count(AccountSession.id).filter(valid),
        func.count(distinct(AccountSession.last_ip)).filter(online)).join(User, User.uid == AccountSession.uid))).one()
    return {"items": [svc.session_out(r, request.state.session_id, username) for r, username in rows],
            "total": total, "page": page, "page_size": 20, "server_time": at, "online_window_seconds": 300,
            "summary": dict(zip(("online_users", "online_sessions", "valid_sessions", "online_ips"), summary)), "geo": geo_status()}


@router.post("/admin/sessions/revoke-ip")
async def revoke_ip(payload: RevokeIP, request: Request, db: AsyncSession = Depends(get_db), user: User = Depends(owner)):
    await confirm_password(db, user, payload.password, request)
    try:
        ip = str(ip_address(payload.ip))
    except ValueError:
        raise HTTPException(422, "IP 地址格式不正确")
    condition = or_(AccountSession.ip == ip, AccountSession.last_ip == ip)
    if not payload.include_current:
        condition = and_(condition, AccountSession.id != request.state.session_id)
    count = await svc.revoke(db, condition, "admin_ip_revoke", user, request, {"note": payload.reason, "ip": ip})
    await db.commit()
    return {"revoked": count, "current_preserved": not payload.include_current, "future_logins_blocked": False}


@router.post("/admin/sessions/{session_id}/revoke")
async def admin_revoke_session(session_id: str, payload: RevokeReason, request: Request,
                               db: AsyncSession = Depends(get_db), user: User = Depends(owner)):
    target = await db.get(AccountSession, session_id)
    if target is None:
        raise HTTPException(404, "会话不存在")
    if target.id == request.state.session_id:
        raise HTTPException(409, "这是当前管理会话，请在个人安全设置中退出")
    count = await svc.revoke(db, AccountSession.id == session_id, "admin_revoke", user, request,
                             {"note": payload.reason, "target_uid": target.uid, "session": session_id})
    await db.commit()
    return {"revoked": count}


@router.get("/admin/session-audit")
async def session_audit(page: int = Query(1, ge=1), uid: str = Query("", max_length=36),
                         db: AsyncSession = Depends(get_db), user: User = Depends(owner)):
    query = select(AuditLog).where(or_(AuditLog.action.startswith("session."), AuditLog.action.startswith("security.")))
    if uid:
        query = query.where(or_(AuditLog.target_uid == uid, AuditLog.actor_uid == uid))
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    rows = (await db.execute(query.order_by(AuditLog.created_time.desc(), AuditLog.id).offset((page - 1) * 20).limit(20))).scalars()
    return {"items": [event_out(r) for r in rows], "total": total, "page": page, "page_size": 20}
