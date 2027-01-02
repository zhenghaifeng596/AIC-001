from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from ai_company.api.deps import CurrentUser, SessionDep, SettingsDep
from ai_company.schemas.approvals import (
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
    ApprovalListResponse,
    ApprovalRead,
    ApprovalWithdrawRequest,
)
from ai_company.services.approvals import (
    ApprovalError,
    ApprovalService,
    ApprovalUnavailable,
)

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _require_enabled(settings: SettingsDep) -> None:
    if not settings.t2_runtime_enabled:
        raise ApprovalUnavailable("T2 最小人工审批 API 在当前环境未启用")


def _http_error(exc: ApprovalError) -> HTTPException:
    return HTTPException(
        status_code=exc.http_status,
        detail={"code": exc.code, "message": str(exc)},
    )


@router.post("", response_model=ApprovalRead, status_code=status.HTTP_201_CREATED)
def create_approval(
    payload: ApprovalCreateRequest,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> ApprovalRead:
    try:
        _require_enabled(settings)
        return ApprovalService(db).create(payload, current_user)
    except ApprovalError as exc:
        raise _http_error(exc) from exc


@router.get("", response_model=ApprovalListResponse)
def list_approvals(
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
    task_id: UUID | None = None,
    status_filter: Annotated[
        str | None, Query(alias="status", pattern="^(pending|approved|rejected|cancelled|expired)$")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApprovalListResponse:
    try:
        _require_enabled(settings)
        items, total = ApprovalService(db).list(
            current_user,
            task_id=task_id,
            status=status_filter,
            limit=limit,
            offset=offset,
        )
        return ApprovalListResponse(items=items, total=total, limit=limit, offset=offset)
    except ApprovalError as exc:
        raise _http_error(exc) from exc


@router.get("/{approval_id}", response_model=ApprovalRead)
def get_approval(
    approval_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> ApprovalRead:
    try:
        _require_enabled(settings)
        return ApprovalService(db).get(approval_id, current_user)
    except ApprovalError as exc:
        raise _http_error(exc) from exc


@router.post("/{approval_id}/decision", response_model=ApprovalRead)
def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> ApprovalRead:
    try:
        _require_enabled(settings)
        return ApprovalService(db).decide(approval_id, payload, current_user)
    except ApprovalError as exc:
        raise _http_error(exc) from exc


@router.post("/{approval_id}/withdraw", response_model=ApprovalRead)
def withdraw_approval(
    approval_id: UUID,
    payload: ApprovalWithdrawRequest,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> ApprovalRead:
    try:
        _require_enabled(settings)
        return ApprovalService(db).withdraw(approval_id, payload, current_user)
    except ApprovalError as exc:
        raise _http_error(exc) from exc
