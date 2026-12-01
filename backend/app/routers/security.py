from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import AccountSession, LoginLog, RefreshToken, SessionCredential, User
from ..schemas import (
    ChangePasswordRequest,
    LoginLogItem,
    LoginLogList,
    SessionItem,
)
from ..security import (
    hash_password,
    validate_password_policy,
    verify_password,
)
from ..services.tokens import revoke_user_sessions

router = APIRouter(prefix="/user", tags=["user"])


@router.put("/password", summary="修改密码（修改后所有设备重新登录）")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.old_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="旧密码错误")

    policy_error = validate_password_policy(payload.new_password)
    if policy_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=policy_error)

    current_user.password_hash = hash_password(payload.new_password)
    current_user.password_changed_at = datetime.now(timezone.utc)

    # 吊销该用户全部 refresh token（所有设备强制下线）
    await revoke_user_sessions(db, current_user.uid)
    from ..services.sessions import audit
    await audit(db, current_user, "security.password_changed", {"reason": "password_changed"}, request)

    await db.commit()
    return {"message": "密码已修改，所有设备已下线，请重新登录"}


@router.get("/sessions", response_model=list[SessionItem], summary="当前登录设备列表")
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RefreshToken)
        .where(RefreshToken.uid == current_user.uid)
        .order_by(RefreshToken.created_time.desc())
        .limit(20)
    )
    return [
        SessionItem(
            id=t.id,
            device=t.device,
            ip=t.ip,
            created_time=t.created_time,
            expires_at=t.expires_at,
            revoked=t.revoked,
        )
        for t in result.scalars().all()
    ]


@router.delete("/sessions/{token_id}", status_code=status.HTTP_204_NO_CONTENT, summary="退出指定设备")
async def revoke_session(
    token_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    token = await db.get(RefreshToken, token_id)
    if token is None or token.uid != current_user.uid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")
    token.revoked = True
    link = await db.get(SessionCredential, token.jti)
    if link:
        from ..services.sessions import revoke
        await revoke(db, (AccountSession.id == link.session_id) & (AccountSession.uid == current_user.uid), "self_revoke", current_user, request)
    await db.commit()
    return None


@router.delete("/sessions", status_code=status.HTTP_204_NO_CONTENT, summary="退出所有设备")
async def revoke_all_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await revoke_user_sessions(db, current_user.uid)
    from ..services.sessions import audit
    await audit(db, current_user, "session.revoke_all", {"reason": "self_revoke_all"}, request)
    await db.commit()
    return None


@router.get("/login-logs", response_model=LoginLogList, summary="我的登录记录")
async def my_login_logs(
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LoginLog)
        .where(LoginLog.uid == current_user.uid)
        .order_by(LoginLog.created_time.desc())
        .limit(min(limit, 100))
    )
    items = [LoginLogItem.model_validate(l) for l in result.scalars().all()]
    return LoginLogList(items=items, total=len(items))


