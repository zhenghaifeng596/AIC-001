from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException

from ai_company.api.deps import (
    CurrentUser,
    ModelProviderDep,
    SessionDep,
    SettingsDep,
)
from ai_company.schemas.manager import ManagerPlanResponse, ManagerSummaryResponse
from ai_company.services.manager import ManagerError, ManagerService

router = APIRouter(prefix="/manager", tags=["ai-manager"])


def _manager_http_error(exc: ManagerError) -> HTTPException:
    return HTTPException(
        status_code=exc.http_status,
        detail={"code": exc.code, "message": str(exc)},
    )


@router.post(
    "/tasks/{task_id}/plan",
    response_model=ManagerPlanResponse,
    summary="AI 总经理理解、拆解并分配任务",
)
def plan_task(
    task_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
    provider: ModelProviderDep,
) -> ManagerPlanResponse:
    try:
        return ManagerService(db, settings, provider).plan_task(task_id, current_user)
    except ManagerError as exc:
        raise _manager_http_error(exc) from exc


@router.post(
    "/tasks/{task_id}/summarize",
    response_model=ManagerSummaryResponse,
    summary="AI 总经理汇总已完成的子任务结果",
)
def summarize_task(
    task_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
    provider: ModelProviderDep,
) -> ManagerSummaryResponse:
    try:
        return ManagerService(db, settings, provider).summarize_task(task_id, current_user)
    except ManagerError as exc:
        raise _manager_http_error(exc) from exc
