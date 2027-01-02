from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ai_company import __version__
from ai_company.api.deps import SessionDep, SettingsDep
from ai_company.schemas.logs import (
    HealthDatabaseCheck,
    HealthLiveResponse,
    HealthReadyChecks,
    HealthReadyResponse,
    HealthResponse,
    HealthWorkerCheck,
)
from ai_company.services.health_probes import (
    WorkerReadinessResult,
    check_database_readiness,
    read_worker_heartbeat,
)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(db: SessionDep, settings: SettingsDep) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="数据库不可用",
        ) from exc
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        database="ok",
    )


@router.get("/health/live", response_model=HealthLiveResponse)
def health_live(settings: SettingsDep) -> HealthLiveResponse:
    """Report only that the API process can answer this request."""

    return HealthLiveResponse(
        status="alive",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
    )


def _not_required_worker() -> HealthWorkerCheck:
    return HealthWorkerCheck(
        required=False,
        evaluated=False,
        ok=None,
        state="not_required",
        reason="worker_not_required",
    )


def _worker_check(result: WorkerReadinessResult) -> HealthWorkerCheck:
    return HealthWorkerCheck(
        required=True,
        evaluated=result.evaluated,
        ok=result.ok,
        state=result.state,
        last_seen_at=result.last_seen_at,
        age_seconds=result.age_seconds,
        reason=result.reason,
    )


@router.get("/health/ready", response_model=HealthReadyResponse)
async def health_ready(settings: SettingsDep) -> HealthReadyResponse | JSONResponse:
    """Report DB readiness and, only when required, a fresh worker heartbeat."""

    checked_at = datetime.now(UTC)
    database_result = await check_database_readiness(settings)
    database_check = HealthDatabaseCheck(
        ok=database_result.ok,
        reason=database_result.reason,
    )

    if not settings.worker_required:
        worker_check = _not_required_worker()
    elif not database_result.ok:
        worker_check = HealthWorkerCheck(
            required=True,
            evaluated=False,
            ok=False,
            state="unknown",
            reason=database_result.reason,
        )
    elif not settings.worker_expected_id or not settings.worker_expected_id.strip():
        worker_check = HealthWorkerCheck(
            required=True,
            evaluated=True,
            ok=False,
            state="unknown",
            reason="worker_unconfigured",
        )
    else:
        try:
            worker_result = read_worker_heartbeat(settings, now=checked_at)
        except Exception:
            # A read/validation error must be fail-closed and must not become
            # an API 500 or leak internal exception details.
            worker_result = WorkerReadinessResult(
                state="corrupt",
                ok=False,
                reason="worker_corrupt",
            )
        worker_check = _worker_check(worker_result)

    ready = database_result.ok and (
        not settings.worker_required or (worker_check.evaluated and worker_check.ok is True)
    )
    response = HealthReadyResponse(
        status="ready" if ready else "not_ready",
        worker_required=settings.worker_required,
        checks=HealthReadyChecks(database=database_check, worker=worker_check),
        checked_at=checked_at,
    )
    if not ready:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=response.model_dump(mode="json"),
        )
    return response
