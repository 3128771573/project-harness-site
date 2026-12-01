"""历史日志清理。

访问记录按请求量增长（每个 API 请求一行），必须按保留期回收，否则
2C2G 机器的磁盘和查询都会慢慢被拖垮。登录日志与审计日志同样处理。
启动时在 lifespan 里拉起一个后台协程，每 CLEANUP_INTERVAL_HOURS 小时跑一次。
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..code_models import CodeEventReceipt
from ..database import SessionLocal
from ..models import AccountMfa, AccountMfaLogin, AccountSession, AuditLog, LoginChallenge, LoginLog, PasskeyChallenge, RefreshToken, SessionCredential, VisitLog
from ..order_models import OrderChallenge, OrderGrant, OrderQueryLog, OrderRateBucket
from ..subdomain_models import SubdomainVisit

logger = logging.getLogger("harness.cleanup")


async def cleanup_once(db: AsyncSession | None = None) -> dict[str, int]:
    """按保留期删除过期日志，返回各表删除条数"""
    now = datetime.now(timezone.utc)
    policy = settings.log_retention
    # PAGE 是可选分析；其他 method（含历史 NULL）按 API 安全记录保护。
    targets = (
        (VisitLog, policy["page_days"], "page_logs", VisitLog.method == "PAGE"),
        (VisitLog, policy["security_days"], "api_logs", or_(VisitLog.method != "PAGE", VisitLog.method.is_(None))),
        (LoginLog, policy["login_days"], "login_logs", None),
        (AuditLog, policy["audit_days"], "audit_logs", None),
        (OrderQueryLog, policy["security_days"], "order_query_logs", None),
        (SubdomainVisit, policy["security_days"], "subdomain_visit_logs", None),
    )
    removed: dict[str, int] = {}
    owns_session = db is None

    session = db or SessionLocal()
    try:
        # Only deduplication receipts expire; anonymous daily totals remain intact.
        await session.execute(delete(CodeEventReceipt).where(CodeEventReceipt.created_time < now-timedelta(days=7)))
        await session.execute(delete(LoginChallenge).where(LoginChallenge.expires_at < now))
        await session.execute(delete(AccountMfaLogin).where(AccountMfaLogin.expires_at < now))
        await session.execute(delete(PasskeyChallenge).where(PasskeyChallenge.expires_at < now))
        await session.execute(update(AccountMfa).where(AccountMfa.pending_until < now)
                              .values(pending_secret=None, pending_session=None, pending_until=None))
        for model, days, name, condition in targets:
            if days <= 0:  # <=0 表示永久保留
                continue
            cutoff = now - timedelta(days=days)
            timestamp = model.created_at if model is OrderQueryLog else model.created_time
            statement = delete(model).where(timestamp < cutoff)
            if condition is not None:
                statement = statement.where(condition)
            result = await session.execute(statement)
            removed[name] = result.rowcount or 0
        removed["visit_logs"] = removed.pop("page_logs", 0) + removed.pop("api_logs", 0)
        for model, field in ((OrderChallenge, OrderChallenge.expires_at), (OrderGrant, OrderGrant.expires_at), (OrderRateBucket, OrderRateBucket.expires_at)):
            await session.execute(delete(model).where(field < now))
        # Security session metadata is retained after expiry for the login-log policy.
        if policy["login_days"] > 0:
            cutoff = now - timedelta(days=policy["login_days"])
            expired_sessions = select(AccountSession.id).where(AccountSession.expires_at < cutoff)
            expired_tokens = select(RefreshToken.jti).where(RefreshToken.expires_at < cutoff)
            await session.execute(delete(SessionCredential).where(or_(SessionCredential.session_id.in_(expired_sessions), SessionCredential.jti.in_(expired_tokens))))
            await session.execute(delete(RefreshToken).where(RefreshToken.expires_at < cutoff))
            await session.execute(delete(AccountSession).where(AccountSession.expires_at < cutoff))
        if owns_session:
            await session.commit()
    finally:
        if owns_session:
            await session.close()

    if any(removed.values()):
        logger.info("历史日志清理完成: %s", removed)
    return removed


async def cleanup_loop() -> None:
    """后台循环：启动先跑一次，之后按间隔执行"""
    interval = max(1, settings.CLEANUP_INTERVAL_HOURS) * 3600
    while True:
        try:
            await cleanup_once()
        except Exception:  # 清理失败不能影响服务
            logger.warning("历史日志清理失败", exc_info=True)
        await asyncio.sleep(interval)
