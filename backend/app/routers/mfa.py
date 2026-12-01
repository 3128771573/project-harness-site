"""Self-service enrollment and disabling of optional authenticator MFA."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import AccountMfa, AccountMfaLogin, AccountSession, MaintenanceRule, User
from ..services import mfa, sessions
from ..services.audit import record_audit
from ..services.client import client_ip
from ..services.order_security import unseal
from .session_security import check_reauth_limit, confirm_password

router = APIRouter(prefix="/user/security/mfa", tags=["account-mfa"])


class PasswordConfirmation(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class SetupConfirmation(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class DisableConfirmation(PasswordConfirmation):
    code: str = Field(min_length=1, max_length=32)


async def lock_current(db, user, request):
    user = await sessions.lock_user(db, user.uid)
    current = await db.get(AccountSession, request.state.session_id, populate_existing=True)
    if not user.is_active or not current or current.revoked_at or mfa.utc(current.expires_at) <= mfa.now():
        raise HTTPException(409, "当前会话已结束，请重新登录")
    return user


def status(setting):
    return {"enabled": bool(setting and setting.secret), "recovery_remaining": len(setting.recovery) if setting and setting.secret else 0}


async def reject_factor(db, user, request, message):
    await record_audit(db, actor=user, action="security.reauth_failed", resource="account_mfa",
                       detail="两步验证失败", ip=client_ip(request), success=False)
    await db.commit()
    raise HTTPException(400, message)


@router.get("")
async def get_status(response: Response, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    return status(await db.get(AccountMfa, user.uid))


@router.post("/setup")
async def setup(payload: PasswordConfirmation, request: Request, response: Response,
                db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    user = await lock_current(db, user, request)
    await confirm_password(db, user, payload.password, request)
    setting = await db.get(AccountMfa, user.uid)
    if setting and setting.secret:
        raise HTTPException(409, "两步验证已开启")
    if setting is None:
        setting = AccountMfa(uid=user.uid)
        db.add(setting)
    secret = mfa.new_secret()
    setting.pending_secret = mfa.store_secret(user.uid, secret)
    setting.pending_session = request.state.session_id
    setting.pending_until = mfa.now() + timedelta(minutes=10)
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"uri": mfa.setup_uri(user.username, secret), "secret": secret, "expires_at": setting.pending_until}


@router.post("/confirm")
async def enable(payload: SetupConfirmation, request: Request, response: Response,
                 db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    user = await lock_current(db, user, request)
    setting = await db.get(AccountMfa, user.uid)
    if not setting or setting.secret or not setting.pending_secret or setting.pending_session != request.state.session_id or not setting.pending_until or mfa.utc(setting.pending_until) <= mfa.now():
        raise HTTPException(409, "设置已失效，请重新获取二维码")
    deploying = (await db.execute(select(MaintenanceRule.enabled).where(MaintenanceRule.key == "deployment"))).scalar_one_or_none()
    if deploying:
        raise HTTPException(503, "网站正在更新，请稍后再开启两步验证")
    await check_reauth_limit(db, user)
    secret = unseal(setting.pending_secret, f"account-mfa:{user.uid}")
    step = mfa.valid_step(secret, payload.code)
    if step is None:
        await reject_factor(db, user, request, "动态码不正确，请核对验证器")
    setting.secret = setting.pending_secret
    setting.pending_secret = setting.pending_session = setting.pending_until = None
    setting.last_step = step
    codes, setting.recovery = mfa.new_recovery_codes(user.uid)
    await sessions.revoke(db, (AccountSession.uid == user.uid) & (AccountSession.id != request.state.session_id),
                          "two_factor_enabled", user, request)
    await sessions.audit(db, user, "security.mfa_enabled", {}, request)
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {**status(setting), "recovery_codes": codes}


@router.post("/disable")
async def disable(payload: DisableConfirmation, request: Request, response: Response,
                  db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    user = await lock_current(db, user, request)
    await confirm_password(db, user, payload.password, request)
    setting = await db.get(AccountMfa, user.uid)
    if not setting or not setting.secret:
        raise HTTPException(409, "两步验证尚未开启")
    if not mfa.consume_factor(setting, payload.code):
        await reject_factor(db, user, request, "验证器动态码或恢复码无效")
    await db.delete(setting)
    await db.execute(delete(AccountMfaLogin).where(AccountMfaLogin.uid == user.uid))
    await sessions.audit(db, user, "security.mfa_disabled", {}, request)
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return status(None)
