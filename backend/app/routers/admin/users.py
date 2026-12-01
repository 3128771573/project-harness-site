"""管理员：账号管理（创建 / 列表 / 启停 / 角色 / 重置密码）"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...deps import get_role_by_name
from ...models import AccountPasskey, User
from ...schemas import (
    AdminResetPasswordRequest,
    AdminUserCreate,
    UserAdminList,
    UserAdminOut,
    UserRoleUpdate,
    UserStatusUpdate,
)
from ...security import ROLE_ADMIN, ROLE_SUPER_ADMIN, hash_password, validate_password_policy
from ...services.audit import record_audit
from ...services.client import client_ip
from ...services.sessions import lock_user
from ...services.tokens import revoke_user_sessions
from ._common import can_manage, require_admin, to_admin_out

router = APIRouter()


@router.post("/users", response_model=UserAdminOut, status_code=201, summary="管理员创建账号")
async def create_user(
    payload: AdminUserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if payload.role != "user" and current_user.role.name != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="只有超级管理员可以创建管理员账号")
    policy_error = validate_password_policy(payload.password)
    if policy_error:
        raise HTTPException(status_code=400, detail=policy_error)
    role = await get_role_by_name(db, payload.role)
    if role is None:
        raise HTTPException(status_code=400, detail="角色不存在")

    username = payload.username.lower()
    email = payload.email.lower() if payload.email else None
    if (await db.execute(select(User).where(func.lower(User.username) == username))).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="用户名或邮箱已存在")

    user = User(
        username=username,
        email=email,
        nickname=payload.nickname,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        password_changed_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        await db.flush()
        # 账号与审计同一事务提交，密码永远不进审计
        await record_audit(
            db,
            actor=current_user,
            action="user.create",
            resource=f"users/{user.uid}",
            target_uid=user.uid,
            detail=f"创建账号 {user.username}，角色 {payload.role}",
            ip=client_ip(request),
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="用户名或邮箱已存在")
    await db.refresh(user)
    return to_admin_out(user)


@router.get("/users", response_model=UserAdminList, summary="用户列表（分页）")
async def admin_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=64),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    filters = []
    if keyword:
        like = f"%{keyword}%"
        filters.append(or_(User.username.ilike(like), User.email.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(User).where(*filters))).scalar_one()
    result = await db.execute(
        select(User)
        .where(*filters)
        .order_by(User.created_time.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return UserAdminList(
        items=[to_admin_out(u) for u in result.scalars().all()],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/users/{uid}/status", response_model=UserAdminOut, summary="禁用/启用用户")
async def admin_user_status(
    uid: str,
    payload: UserStatusUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    target = await db.get(User, uid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    can_manage(current_user, target)
    if target.uid == current_user.uid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能禁用自己")

    target.is_active = payload.is_active
    if not payload.is_active:
        await revoke_user_sessions(db, uid)
    await record_audit(
        db,
        actor=current_user,
        action="user.status",
        resource=f"users/{uid}",
        target_uid=uid,
        detail=f"{'启用' if payload.is_active else '禁用'}用户 {target.username}",
        ip=client_ip(request),
    )
    await db.commit()
    await db.refresh(target)
    return to_admin_out(target)


@router.patch("/users/{uid}/role", response_model=UserAdminOut, summary="修改用户角色")
async def admin_user_role(
    uid: str,
    payload: UserRoleUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    target = await db.get(User, uid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    new_role = await get_role_by_name(db, payload.role)
    if new_role is None:
        raise HTTPException(status_code=400, detail="角色不存在")

    target_role_name = target.role.name if target.role else None

    # super_admin 保护：管理 admin 及以上角色需要 super_admin
    if target_role_name in (ROLE_ADMIN, ROLE_SUPER_ADMIN) or payload.role in (ROLE_ADMIN, ROLE_SUPER_ADMIN):
        if current_user.role.name != ROLE_SUPER_ADMIN:
            await record_audit(
                db,
                actor=current_user,
                action="user.role.denied",
                resource=f"users/{uid}",
                target_uid=uid,
                detail=f"尝试修改 {target.username} 角色为 {payload.role}（无权限）",
                ip=client_ip(request),
                success=False,
                commit=True,
            )
            raise HTTPException(status_code=403, detail="只有 super_admin 可以管理 admin 角色")

    can_manage(current_user, target)
    if target.uid == current_user.uid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能修改自己的角色")

    old_role = target_role_name or "none"
    target.role_id = new_role.id
    await record_audit(
        db,
        actor=current_user,
        action="user.role",
        resource=f"users/{uid}",
        target_uid=uid,
        detail=f"修改 {target.username} 角色: {old_role} -> {payload.role}",
        ip=client_ip(request),
    )
    await db.commit()
    await db.refresh(target)
    return to_admin_out(target)


@router.post("/users/{uid}/reset-password", summary="管理员重置密码")
async def admin_reset_password(
    uid: str,
    payload: AdminResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    target = await db.get(User, uid)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    target = await lock_user(db, uid)
    can_manage(current_user, target)

    policy_error = validate_password_policy(payload.new_password)
    if policy_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=policy_error)

    target.password_hash = hash_password(payload.new_password)
    target.password_changed_at = datetime.now(timezone.utc)
    revoked = await revoke_user_sessions(db, uid)
    removed = await db.execute(delete(AccountPasskey).where(AccountPasskey.uid == uid))
    await record_audit(
        db,
        actor=current_user,
        action="user.password.reset",
        resource=f"users/{uid}",
        target_uid=uid,
        detail=f"管理员重置用户 {target.username} 密码，吊销 {revoked} 个会话、移除 {removed.rowcount} 个通行密钥",
        ip=client_ip(request),
    )
    await db.commit()
    return {"message": f"已重置 {target.username} 的密码，该用户所有设备已下线"}
