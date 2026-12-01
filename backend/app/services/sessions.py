"""有状态会话绑定访问/刷新令牌，撤销在下一次受保护请求立即生效。"""
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select, update

from ..config import settings
from ..models import AccountSession, RefreshToken, SecurityPreference, SessionCredential, User
from .audit import record_audit
from .client import client_ip, parse_device
from .geolocation import lookup


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


async def audit(db, actor, action, context, request=None, uid=None):
    await record_audit(db, actor=actor, action=action, resource="account_session", target_uid=uid or actor.uid,
                       detail=json.dumps(context, ensure_ascii=False)[:4096], ip=client_ip(request) if request else None)


async def lock_user(db, uid):
    # Logins and preference changes serialize on the same user row (PostgreSQL).
    return (await db.execute(select(User).where(User.uid == uid).with_for_update(of=User).execution_options(populate_existing=True))).scalar_one()


async def revoke(db, condition, reason, actor, request=None, context=None):
    at = now()
    payload = {"reason": reason, "at": at.isoformat(), **(context or {})}
    rows = (await db.execute(select(AccountSession.id, AccountSession.uid).where(
        condition, AccountSession.revoked_at.is_(None), AccountSession.expires_at > at))).all()
    ids = [r.id for r in rows]
    if ids:
        await db.execute(update(AccountSession).where(AccountSession.id.in_(ids), AccountSession.revoked_at.is_(None))
                         .values(revoked_at=at, revoke_context=payload))
        jtis = select(SessionCredential.jti).where(SessionCredential.session_id.in_(ids))
        await db.execute(update(RefreshToken).where(RefreshToken.jti.in_(jtis)).values(revoked=True))
    targets = {r.uid for r in rows} or {actor.uid}
    for uid in targets:
        await audit(db, actor, "session.revoke", {"reason": reason, "count": sum(r.uid == uid for r in rows), **(context or {})}, request, uid=uid)
    return len(ids)


async def new_session(db, user, request):
    ip = client_ip(request)
    ua = request.headers.get("user-agent", "")[:512]
    location = lookup(ip)
    previous = (await db.execute(select(AccountSession).where(AccountSession.uid == user.uid)
                                .order_by(AccountSession.created_at.desc()).limit(1))).scalar_one_or_none()
    at = now()
    event = {"time": at.isoformat(), "ip": ip, "device": parse_device(ua), "location": location}
    reasons = []
    if previous:
        if ua != previous.user_agent:
            reasons.append("device_changed")
        before = previous.location or {}
        # Only compare known localizations. Missing data or an ISP-only change is not an '异地' finding.
        if before.get("source") == location.get("source") == "ip2region":
            a = tuple(before.get(k) for k in ("country", "province", "city"))
            b = tuple(location.get(k) for k in ("country", "province", "city"))
            if a != b and a[0] and b[0]:
                reasons.append("region_changed")
        if ip != previous.ip:
            reasons.append("network_changed")
    risk = {"reasons": reasons, "login": event}
    if previous:
        risk["previous"] = {"time": utc(previous.created_at).isoformat(), "ip": previous.ip,
                            "device": previous.device, "location": previous.location}
    preference = await db.get(SecurityPreference, user.uid)
    if preference and preference.single_session:
        await revoke(db, AccountSession.uid == user.uid, "single_session", user, request, {"login": event})
    session = AccountSession(id=str(uuid.uuid4()), uid=user.uid, ip=ip, last_ip=ip, user_agent=ua,
                             device=parse_device(ua), location=location, risk=risk, created_at=at, last_seen_at=at,
                             expires_at=at + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))
    db.add(session)
    await audit(db, user, "session.login", risk, request)
    return session


async def require_session(db, payload, request=None):
    sid = payload.get("sid")
    if not sid:
        raise HTTPException(401, detail={"code": "session_upgrade", "message": "账号安全策略已升级，请重新登录"})
    session = await db.get(AccountSession, sid)
    if session is None or session.uid != payload.get("sub"):
        raise HTTPException(401, detail={"code": "session_invalid", "message": "会话不存在，请重新登录"})
    if session.revoked_at is not None:
        event = {**(session.revoke_context or {}), "session": {"time": utc(session.created_at).isoformat(),
                 "ip": session.last_ip or session.ip, "device": session.device, "location": session.last_location or session.location}}
        raise HTTPException(401, detail={"code": "session_revoked", "message": "此会话已安全退出", "event": event})
    if utc(session.expires_at) <= now():
        raise HTTPException(401, detail={"code": "session_expired", "message": "会话已过期，请重新登录"})
    if request is not None:
        request.state.session_id = session.id
    return session


def session_out(session, current_sid=None, username=None):
    at = now()
    active = session.revoked_at is None and utc(session.expires_at) > at
    return {"id": session.id, "uid": session.uid, "username": username, "ip": session.ip,
            "last_ip": session.last_ip, "device": session.device, "location": session.last_location or session.location,
            "login_location": session.location,
            "created_at": session.created_at, "last_seen_at": session.last_seen_at, "expires_at": session.expires_at,
            "current": session.id == current_sid, "active": active,
            "online": active and utc(session.last_seen_at) >= at - timedelta(minutes=5),
            "revoked_at": session.revoked_at, "revoke_context": session.revoke_context, "risk": session.risk}
