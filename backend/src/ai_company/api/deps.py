from __future__ import annotations

from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.models import User
from ai_company.llm.base import ModelProvider
from ai_company.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_model_provider(request: Request) -> ModelProvider:
    return request.app.state.model_provider


def get_db(request: Request) -> Generator[Session, None, None]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ModelProviderDep = Annotated[ModelProvider, Depends(get_model_provider)]


def invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="认证凭据无效或已过期",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: SessionDep,
    settings: SettingsDep,
) -> User:
    if credentials is None:
        raise invalid_credentials()
    token = credentials.credentials
    user_id = decode_access_token(token, settings)
    if user_id is None:
        raise invalid_credentials()
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise invalid_credentials()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_privileged_user(current_user: CurrentUser) -> User:
    if current_user.role not in {"founder", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要创始人或管理员权限",
        )
    return current_user


AdminUser = Annotated[User, Depends(require_privileged_user)]


def require_founder_user(current_user: CurrentUser) -> User:
    if current_user.role != "founder":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要创始人权限",
        )
    return current_user


FounderUser = Annotated[User, Depends(require_founder_user)]


def require_task_access(task_owner_id: UUID | None, current_user: User) -> None:
    if current_user.role in {"founder", "admin"}:
        return
    if task_owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该任务",
        )
