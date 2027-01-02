from __future__ import annotations

import hashlib
import math
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from ai_company.api.deps import CurrentUser, SessionDep, SettingsDep
from ai_company.db.models import AuthLoginThrottle, User
from ai_company.schemas.auth import (
    BootstrapRequest,
    LoginRequest,
    TokenResponse,
    UserRead,
)
from ai_company.security import (
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_LOGIN_ATTEMPTS = 5
LOGIN_FAILURE_WINDOW = timedelta(minutes=15)
LOGIN_LOCK_DURATION = timedelta(minutes=15)
_DUMMY_PASSWORD_HASH = hash_password("A4-throttle-dummy-password-9f413d")


def _normalize_email(email: object) -> str:
    return str(email).strip().lower()


def _throttle_key(email: object) -> str:
    return hashlib.sha256(_normalize_email(email).encode("utf-8")).hexdigest()


def _throttled_error(now: datetime, locked_until: datetime) -> HTTPException:
    retry_after = max(1, math.ceil((locked_until - now).total_seconds()))
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="登录尝试过多，请稍后重试",
        headers={"Retry-After": str(retry_after)},
    )


def _get_throttle_for_update(db: SessionDep, email: object) -> AuthLoginThrottle:
    key = _throttle_key(email)
    db.execute(
        pg_insert(AuthLoginThrottle)
        .values(email_key=key)
        .on_conflict_do_nothing(index_elements=[AuthLoginThrottle.email_key])
    )
    throttle = db.scalar(
        select(AuthLoginThrottle).where(AuthLoginThrottle.email_key == key).with_for_update()
    )
    assert throttle is not None
    return throttle


@router.post(
    "/bootstrap",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建首位创始人（仅空数据库可用）",
)
def bootstrap_founder(payload: BootstrapRequest, db: SessionDep) -> User:
    # Serialize concurrent first-run requests; the lock is released at transaction end.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": "bootstrap-first-user"},
    )
    if db.scalar(select(func.count()).select_from(User)) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="系统已有用户；不能再次初始化创始人",
        )
    user = User(
        email=_normalize_email(payload.email),
        display_name=payload.display_name,
        role="founder",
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


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: SessionDep, settings: SettingsDep) -> TokenResponse:
    now = datetime.now(UTC)
    throttle = _get_throttle_for_update(db, payload.email)
    if throttle.locked_until is not None and throttle.locked_until > now:
        error = _throttled_error(now, throttle.locked_until)
        db.rollback()
        raise error
    if throttle.locked_until is not None and throttle.locked_until <= now:
        throttle.failed_attempts = 0
        throttle.first_failed_at = None
        throttle.last_failed_at = None
        throttle.locked_until = None
    if throttle.last_failed_at is not None and now - throttle.last_failed_at > LOGIN_FAILURE_WINDOW:
        throttle.failed_attempts = 0
        throttle.first_failed_at = None

    user = db.scalar(select(User).where(func.lower(User.email) == _normalize_email(payload.email)))
    if user is None:
        verify_password(payload.password, _DUMMY_PASSWORD_HASH)
        credential_valid = False
    else:
        credential_valid = verify_password(payload.password, user.password_hash or "")
        credential_valid = credential_valid and user.is_active

    if not credential_valid:
        if throttle.first_failed_at is None:
            throttle.first_failed_at = now
        throttle.failed_attempts += 1
        throttle.last_failed_at = now
        if throttle.failed_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            throttle.locked_until = now + LOGIN_LOCK_DURATION
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="邮箱或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    throttle.failed_attempts = 0
    throttle.first_failed_at = None
    throttle.last_failed_at = None
    throttle.locked_until = None
    db.commit()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, settings),
        expires_in_minutes=settings.access_token_expire_minutes,
    )


@router.get("/me", response_model=UserRead)
def get_me(current_user: CurrentUser) -> User:
    return current_user
