from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ai_company.api.deps import AdminUser, FounderUser, SessionDep
from ai_company.db.models import Department, User
from ai_company.schemas.auth import UserCreateRequest, UserRead, UserUpdateRequest
from ai_company.security import hash_password

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建用户（创始人/管理员）",
)
def create_user(payload: UserCreateRequest, db: SessionDep, current_user: AdminUser) -> User:
    if current_user.role != "founder" and payload.role in {"founder", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有创始人可以创建创始人或管理员",
        )
    if payload.department_id is not None and db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="部门不存在")
    user = User(
        email=str(payload.email).strip().lower(),
        display_name=payload.display_name,
        role=payload.role,
        department_id=payload.department_id,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="邮箱已存在") from exc
    db.refresh(user)
    return user


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="修改用户角色或启停（仅创始人，保护最后活跃 Founder）",
)
def update_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    db: SessionDep,
    current_user: FounderUser,
) -> User:
    """Founder-only role/activation update; no password material accepted."""

    # Serialize every founder change over all founder rows.  This makes the
    # last-active-founder check race-safe when two founders act concurrently.
    db.scalars(select(User).where(User.role == "founder").order_by(User.id).with_for_update()).all()
    target = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if target is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="用户不存在")

    new_role = target.role if payload.role is None else payload.role
    new_is_active = target.is_active if payload.is_active is None else payload.is_active
    if target.id == current_user.id and (new_role != "founder" or new_is_active is False):
        db.rollback()
        raise HTTPException(status_code=409, detail="创始人不能停用或降级自己")

    # Identity-map objects loaded before waiting on the row locks can carry a
    # stale is_active value.  Re-read the count with a fresh statement after
    # the locks are held (READ COMMITTED sees the winner's committed change).
    active_founders = int(
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "founder", User.is_active.is_(True))
        )
        or 0
    )
    if (
        target.role == "founder"
        and target.is_active
        and (new_role != "founder" or not new_is_active)
        and active_founders <= 1
    ):
        db.rollback()
        raise HTTPException(status_code=409, detail="必须保留至少一个活跃创始人")

    target.role = new_role
    target.is_active = new_is_active
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="用户数据违反约束") from exc
    db.refresh(target)
    return target
