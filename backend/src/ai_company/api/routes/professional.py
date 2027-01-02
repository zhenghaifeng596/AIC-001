from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException

from ai_company.api.deps import (
    CurrentUser,
    ModelProviderDep,
    SessionDep,
    SettingsDep,
)
from ai_company.schemas.specialists import (
    QualityReviewResponse,
    SpecialistCatalogResponse,
    SpecialistInfo,
    SpecialistRunRequest,
    SpecialistRunResponse,
)
from ai_company.services.professional import (
    ProfessionalAgentError,
    QualityReviewService,
    SpecialistService,
)
from ai_company.services.specialist_catalog import catalog_infos
from ai_company.services.technology_center import is_t2_execution_slug
from ai_company.services.technology_execution import TechnologyExecutionService

router = APIRouter(tags=["professional-agents"])


def _professional_http_error(exc: ProfessionalAgentError) -> HTTPException:
    return HTTPException(
        status_code=exc.http_status,
        detail={"code": exc.code, "message": str(exc)},
    )


@router.get(
    "/specialists/catalog",
    response_model=SpecialistCatalogResponse,
    summary="查看已登记的专业智能体",
)
def specialist_catalog(_: CurrentUser) -> SpecialistCatalogResponse:
    return SpecialistCatalogResponse(items=[SpecialistInfo(**item) for item in catalog_infos()])


@router.post(
    "/specialists/tasks/{task_id}/run",
    response_model=SpecialistRunResponse,
    summary="让指定专业智能体执行一个已分配部门任务",
)
def run_specialist(
    task_id: UUID,
    payload: SpecialistRunRequest,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
    provider: ModelProviderDep,
) -> SpecialistRunResponse:
    try:
        if is_t2_execution_slug(payload.specialist_slug):
            return TechnologyExecutionService(db, settings, provider).run_task(
                task_id, payload, current_user
            )
        return SpecialistService(db, settings, provider).run_task(task_id, payload, current_user)
    except ProfessionalAgentError as exc:
        raise _professional_http_error(exc) from exc


@router.post(
    "/quality/tasks/{task_id}/review",
    response_model=QualityReviewResponse,
    summary="质量审核智能体审核已汇总的根任务",
)
def review_quality(
    task_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
    provider: ModelProviderDep,
) -> QualityReviewResponse:
    try:
        return QualityReviewService(db, settings, provider).review_task(task_id, current_user)
    except ProfessionalAgentError as exc:
        raise _professional_http_error(exc) from exc
