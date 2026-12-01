"""管理员：会话（refresh token）查看与吊销"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...models import AccountSession, RefreshToken, SessionCredential, User
from ...schemas import RefreshTokenAdminOut
from ...services.audit import record_audit
from ...services.client import client_ip
from ...services.tokens import revoke_user_sessions
from ._common import can_manage, require_admin

router = APIRouter()


@router.get("/tokens", response_model=list[RefreshTokenAdminOut], summary="查看活跃刷新令牌")
async def admin_tokens(
    include_revoked: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    stmt = select(RefreshToken, User.username).join(User, User.uid == RefreshToken.uid)
    if not include_revoked:
        stmt = stmt.where(RefreshToken.revoked.is_(False))
    stmt = stmt.order_by(RefreshToken.created_time.desc()).limit(limit)
    rows = (await db.execute(stmt)).all()
    return [
        RefreshTokenAdminOut(
            id=token.id,
            uid=token.uid,
            username=username,
            created_time=token.created_time,
            expires_at=token.expires_at,
            revoked=token.revoked,
        )
        for token, username in rows
    ]


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT, summary="吊销指定刷新令牌")
async def revoke_token(
    token_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    token = await db.get(RefreshToken, token_id)
    if token is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="令牌不存在")
    target = await db.get(User, token.uid)
    if target:
        can_manage(current_user, target)

    token.revoked = True
    link = await db.get(SessionCredential, token.jti)
    if link:
        from ...services.sessions import revoke
        await revoke(db, AccountSession.id == link.session_id, "admin_revoke", current_user, request)
    await record_audit(
        db,
        actor=current_user,
        action="token.revoke",
        resource=f"tokens/{token_id}",
        target_uid=token.uid,
        detail=f"吊销 {target.username if target else token.uid} 的一个会话",
        ip=client_ip(request),
    )
    await db.commit()
    return None


@router.delete("/tokens/user/{uid}", status_code=status.HTTP_204_NO_CONTENT, summary="吊销某用户全部令牌")
async def revoke_user_tokens(
    uid: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    target = await db.get(User, uid)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    can_manage(current_user, target)

    revoked = await revoke_user_sessions(db, uid)
    await record_audit(
        db,
        actor=current_user,
        action="user.sessions.revoke",
        resource=f"users/{uid}",
        target_uid=uid,
        detail=f"吊销用户 {target.username} 全部 {revoked} 个会话",
        ip=client_ip(request),
    )
    await db.commit()
    return None
