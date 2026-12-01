"""One-use login challenges and a serialized rolling failure window."""
import hashlib
import hmac
import math
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import BigInteger, cast, func, or_, select, update

from ..config import settings
from ..models import LoginChallenge, LoginLog
from .order_security import captcha_image

WINDOW = timedelta(minutes=15)


def digest(domain, value):
    return hmac.new(settings.JWT_SECRET.encode(), (domain + '\0' + value).encode(), hashlib.sha256).hexdigest()


def new_answer():
    return "".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(5))


async def lock_limits(db, *scopes):
    if db.get_bind().dialect.name == "postgresql":
        keys = {int.from_bytes(bytes.fromhex(digest("login-lock", scope))[:8], "big", signed=True) for scope in scopes}
        for key in sorted(keys):
            await db.execute(select(func.pg_advisory_xact_lock(cast(key, BigInteger))))


async def issue_challenge(db, source, user_agent):
    fingerprint = digest("login-source", source)
    await lock_limits(db, "challenge:" + fingerprint)
    now = datetime.now(timezone.utc)
    count = (await db.execute(select(func.count()).select_from(LoginChallenge).where(
        LoginChallenge.source == fingerprint, LoginChallenge.created_at > now - timedelta(minutes=1),
    ))).scalar_one()
    if count >= 15:
        raise HTTPException(429, "验证码请求过多，请稍后重试", headers={"Retry-After": "60"})
    answer = new_answer()
    challenge_id = secrets.token_hex(16)
    expiry = now + timedelta(minutes=2)
    db.add(LoginChallenge(id=challenge_id, source=fingerprint, client=digest("login-client", source + '|' + user_agent),
                          answer_hash=digest("login-answer", challenge_id + answer), created_at=now, expires_at=expiry))
    await db.commit()
    return {"id": challenge_id, "image": captcha_image(answer), "expires_at": expiry}


async def consume_challenge(db, source, user_agent, challenge_id, answer):
    result = await db.execute(update(LoginChallenge).where(
        LoginChallenge.id == challenge_id, LoginChallenge.consumed.is_(False),
        LoginChallenge.expires_at > datetime.now(timezone.utc),
        LoginChallenge.client == digest("login-client", source + '|' + user_agent),
    ).values(consumed=True).returning(LoginChallenge.answer_hash))
    expected = result.scalar_one_or_none()
    await db.commit()
    return expected is not None and hmac.compare_digest(expected, digest("login-answer", challenge_id + answer.strip().upper()))


async def check_failures(db, account, ip, user):
    aliases = {account}
    if user:
        aliases.update(value.lower() for value in (user.username, user.email) if value)
    subject = LoginLog.email.in_(aliases)
    if user:
        subject = or_(subject, LoginLog.uid == user.uid)
    await lock_limits(db, "ip:" + (ip or "unknown"), *("account:" + alias for alias in aliases))
    now = datetime.now(timezone.utc)
    retry_after = 0
    for criterion, limit in ((subject, 10), (LoginLog.ip == ip, 30)):
        threshold = (await db.execute(select(LoginLog.created_time).where(
            LoginLog.success.is_(False), LoginLog.created_time > now - WINDOW, criterion,
        ).order_by(LoginLog.created_time.desc()).offset(limit - 1).limit(1))).scalar_one_or_none()
        if threshold is not None:
            threshold = threshold.replace(tzinfo=timezone.utc) if threshold.tzinfo is None else threshold
            retry_after = max(retry_after, math.ceil((threshold + WINDOW - now).total_seconds()))
    if retry_after:
        raise HTTPException(429, "登录尝试过多，请稍后重试", headers={"Retry-After": str(retry_after)})
