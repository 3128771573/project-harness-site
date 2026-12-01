"""刷新令牌（登录会话）批量操作。

改密、管理员重置密码、退出所有设备、管理员踢人，本质都是"把这人的
未吊销 refresh token 全标成 revoked"。原来这段逻辑在 4 处各写了一遍，
收敛到这里（函数内不 commit，由调用方决定事务边界）。
"""
from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AccountSession, RefreshToken


async def revoke_user_sessions(db: AsyncSession, uid: str) -> int:
    """吊销指定用户全部未吊销会话，返回吊销条数"""
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.uid == uid, RefreshToken.revoked.is_(False))
    )
    tokens = result.scalars().all()
    for token in tokens:
        token.revoked = True
    at = datetime.now(timezone.utc)
    await db.execute(update(AccountSession).where(AccountSession.uid == uid, AccountSession.revoked_at.is_(None))
                     .values(revoked_at=at, revoke_context={"reason": "account_security", "at": at.isoformat()}))
    return len(tokens)


async def active_session_count(db: AsyncSession, uid: str) -> int:
    """统计指定用户当前有效会话数"""
    from sqlalchemy import func

    return (
        await db.execute(
            select(func.count())
            .select_from(RefreshToken)
            .where(RefreshToken.uid == uid, RefreshToken.revoked.is_(False))
            .where(RefreshToken.expires_at > datetime.now(timezone.utc))
        )
    ).scalar_one()
