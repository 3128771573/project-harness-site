from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from starlette.concurrency import run_in_threadpool
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import AccountMfa, AccountMfaLogin, AccountSession, RefreshToken, SessionCredential, User
from ..schemas import LoginRequest, RefreshRequest, SecondFactorRequest, Token, UserOut
from ..security import create_access_token, create_refresh_token, decode_token, verify_password
from ..services.loginlog import record_login, update_last_login
from ..services.visitlog import parse_client
from ..services import sessions as session_svc
from ..services import mfa
from ..services.login_security import check_failures, consume_challenge, issue_challenge

router = APIRouter(prefix="/auth", tags=["auth"])


async def _issue_tokens(db: AsyncSession, user: User, request: Request, session: AccountSession) -> Token:
    ip, ua = parse_client(request)
    refresh, jti, expires_at = create_refresh_token(user.uid, session.id)
    db.add(RefreshToken(uid=user.uid, jti=jti, expires_at=expires_at, device=(ua or "")[:128], ip=ip))
    db.add(SessionCredential(jti=jti, session_id=session.id))
    session.expires_at = expires_at
    await db.commit()
    return Token(access_token=create_access_token(user.uid, session.id), refresh_token=refresh,
                 user=UserOut.model_validate(user), security_notice=session.risk if session.risk.get("reasons") else None)


async def complete_login(db, user, account, ip, ua, request):
    await record_login(db, uid=user.uid, email=account, ip=ip, user_agent=ua, success=True, commit=False)
    await update_last_login(db, user, ip, commit=False)
    session = await session_svc.new_session(db, user, request)
    return await _issue_tokens(db, user, request, session)


@router.post("/challenge")
async def login_challenge(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip, ua = parse_client(request)
    response.headers["Cache-Control"] = "no-store"
    return await issue_challenge(db, ip or "unknown", (ua or "")[:512])


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip, ua = parse_client(request)
    account = payload.account.strip().lower()
    response.headers["Cache-Control"] = "no-store"
    if not await consume_challenge(db, ip or "unknown", (ua or "")[:512], payload.challenge_id, payload.captcha):
        raise HTTPException(400, detail="验证码错误或已失效，请换一张", headers={"Cache-Control": "no-store"})
    result = await db.execute(select(User).where(or_(func.lower(User.username) == account, func.lower(User.email) == account)).limit(2))
    matches = result.scalars().all()
    user = matches[0] if len(matches) == 1 else None
    await check_failures(db, account, ip, user)
    if user is None or len(payload.password.encode()) > 72 or not await run_in_threadpool(verify_password, payload.password, user.password_hash):
        await record_login(db, uid=user.uid if user else None, email=account, ip=ip, user_agent=ua, success=False, reason="账号或密码错误")
        raise HTTPException(status_code=401, detail="账号或密码错误")
    if not user.is_active:
        await record_login(db, uid=user.uid, email=account, ip=ip, user_agent=ua, success=False, reason="账号已禁用")
        raise HTTPException(status_code=403, detail="账号已被禁用")
    verified_hash = user.password_hash
    user = await session_svc.lock_user(db, user.uid)
    if user.password_hash != verified_hash and not await run_in_threadpool(verify_password, payload.password, user.password_hash):
        await record_login(db, uid=user.uid, email=account, ip=ip, user_agent=ua, success=False, reason="账号或密码错误")
        raise HTTPException(401, detail="账号或密码错误")
    if not user.is_active:
        raise HTTPException(403, detail="账号已被禁用")
    factor = await db.get(AccountMfa, user.uid)
    if factor and factor.secret:
        ticket = await mfa.create_login(db, user, ip, ua)
        raise HTTPException(409, {"code": "mfa_required", "challenge": ticket}, headers={"Cache-Control": "no-store"})
    return await complete_login(db, user, account, ip, ua, request)


@router.post("/login/second-factor", response_model=Token)
async def second_factor(payload: SecondFactorRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip, ua = parse_client(request)
    response.headers["Cache-Control"] = "no-store"
    expired = HTTPException(400, {"code": "mfa_expired", "message": "登录验证已失效，请重新输入密码"})
    key = mfa.token_id(payload.challenge)
    challenge = await db.get(AccountMfaLogin, key)
    if not mfa.valid_login(challenge, ip, ua):
        raise expired
    user = await db.get(User, challenge.uid)
    if user is None:
        raise expired
    await check_failures(db, user.username.lower(), ip, user)
    user = await session_svc.lock_user(db, user.uid)
    challenge = await db.get(AccountMfaLogin, key, populate_existing=True)
    if not mfa.valid_login(challenge, ip, ua) or not user.is_active or challenge.password_version != mfa.password_version(user):
        raise expired
    factor = await db.get(AccountMfa, user.uid, populate_existing=True)
    if factor is None or not factor.secret:
        raise expired
    if not mfa.consume_factor(factor, payload.code):
        await record_login(db, uid=user.uid, email=user.username.lower(), ip=ip, user_agent=ua,
                           success=False, reason="两步验证失败")
        raise HTTPException(401, "验证器或恢复码无效，请检查后重试")
    await db.delete(challenge)
    return await complete_login(db, user, user.username.lower(), ip, ua, request)


@router.post("/refresh", response_model=Token)
async def refresh(payload: RefreshRequest, request: Request, db: AsyncSession = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="刷新凭证无效")
    session = await session_svc.require_session(db, data)
    result = await db.execute(update(RefreshToken).where(
        RefreshToken.jti == data.get("jti"), RefreshToken.uid == data.get("sub"),
        RefreshToken.revoked.is_(False), RefreshToken.expires_at > datetime.now(timezone.utc),
    ).values(revoked=True).returning(RefreshToken.id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=401, detail="刷新凭证已失效")
    user = await db.get(User, data.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="用户不存在或已禁用")
    return await _issue_tokens(db, user, request, session)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest, request: Request, db: AsyncSession = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if data and data.get("type") == "refresh":
        token = (await db.execute(select(RefreshToken).where(RefreshToken.jti == data.get("jti"), RefreshToken.uid == data.get("sub")))).scalar_one_or_none()
        # A logout already in flight may carry the preceding, rotated refresh token.
        # Its recorded session binding still proves which session must be ended.
        binding = await db.get(SessionCredential, data.get("jti")) if token else None
        if token and binding and binding.session_id == data.get("sid"):
            user = await db.get(User, data.get("sub"))
            if user:
                await session_svc.revoke(db, (AccountSession.id == data["sid"]) & (AccountSession.uid == user.uid), "logout", user, request)
        await db.execute(update(RefreshToken).where(
            RefreshToken.jti == data.get("jti"), RefreshToken.uid == data.get("sub")
        ).values(revoked=True))
        await db.commit()
