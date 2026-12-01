"""审计日志记录。

默认只把记录挂进当前事务并 flush（不 commit），由调用方与业务写一起 commit，
保证"业务成功 = 审计存在"，不会出现业务已提交但审计丢失的中间态。
需要立即落盘的场景（例如拒绝操作后马上抛错）传 commit=True。
"""
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog, User


async def record_audit(
    db: AsyncSession,
    *,
    actor: User | None,
    action: str,
    resource: str | None = None,
    target_uid: str | None = None,
    detail: str | None = None,
    ip: str | None = None,
    success: bool = True,
    commit: bool = False,
) -> None:
    db.add(
        AuditLog(
            actor_uid=actor.uid if actor else None,
            actor_name=actor.username if actor else "system",
            action=action,
            resource=resource,
            target_uid=target_uid,
            detail=detail,
            ip=ip,
            success=success,
        )
    )
    if commit:
        await db.commit()
    else:
        await db.flush()
