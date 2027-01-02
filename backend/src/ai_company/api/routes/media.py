from __future__ import annotations

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_company.api.deps import (
    CurrentUser,
    SessionDep,
    SettingsDep,
    require_task_access,
)
from ai_company.api.routes.logs import query_logs
from ai_company.db.models import MediaProject, MediaVersion, MediaWorkflowRun, Task, User
from ai_company.schemas.logs import LogLevel, TaskLogListResponse
from ai_company.schemas.media import (
    MediaProjectCreate,
    MediaProjectDetail,
    MediaProjectListResponse,
    MediaProjectRead,
    MediaVersionCreate,
    MediaVersionListResponse,
    MediaVersionRead,
    MediaWorkflowRunCreate,
    MediaWorkflowRunListResponse,
    MediaWorkflowRunRead,
    WorkflowCode,
    WorkflowRunCompleteRequest,
    WorkflowRunFailRequest,
    WorkflowRunStatus,
)
from ai_company.services.media import (
    MediaIdempotencyConflictError,
    MediaProjectNumberExhaustedError,
    MediaWorkflowStateError,
    create_media_project,
    create_media_version,
    create_workflow_run,
    transition_workflow_run,
)
from ai_company.services.tasks import TaskNumberExhaustedError

router = APIRouter(prefix="/media", tags=["media"])


def _is_privileged(user: User) -> bool:
    return user.role in {"founder", "admin"}


def _can_access_project(project: MediaProject, user: User) -> bool:
    return _is_privileged(user) or user.id in {project.owner_id, project.created_by_id}


def _get_project(db: Session, project_id: UUID, user: User, *, lock: bool = False) -> MediaProject:
    statement = select(MediaProject).where(MediaProject.id == project_id)
    if lock:
        statement = statement.with_for_update()
    project = db.scalar(statement)
    if project is None:
        raise HTTPException(status_code=404, detail="媒体项目不存在")
    if not _can_access_project(project, user):
        raise HTTPException(status_code=403, detail="无权访问该媒体项目")
    return project


def _get_version(db: Session, version_id: UUID, user: User) -> MediaVersion:
    version = db.get(MediaVersion, version_id)
    if version is None:
        raise HTTPException(status_code=404, detail="媒体版本不存在")
    project = db.get(MediaProject, version.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="媒体项目不存在")
    if not _can_access_project(project, user):
        raise HTTPException(status_code=403, detail="无权访问该媒体项目")
    return version


def _get_workflow_run(
    db: Session, run_id: UUID, user: User, *, lock: bool = False
) -> MediaWorkflowRun:
    statement = select(MediaWorkflowRun).where(MediaWorkflowRun.id == run_id)
    if lock:
        statement = statement.with_for_update()
    run = db.scalar(statement)
    if run is None:
        raise HTTPException(status_code=404, detail="媒体工作流运行不存在")
    project = db.get(MediaProject, run.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="媒体项目不存在")
    if not _can_access_project(project, user):
        raise HTTPException(status_code=403, detail="无权访问该媒体项目")
    return run


def _project_detail(db: Session, project: MediaProject) -> MediaProjectDetail:
    current = db.scalar(
        select(MediaVersion).where(
            MediaVersion.project_id == project.id, MediaVersion.is_current.is_(True)
        )
    )
    return MediaProjectDetail(
        **MediaProjectRead.model_validate(project).model_dump(),
        current_version=MediaVersionRead.model_validate(current) if current else None,
    )


def _state_error(db: Session, exc: Exception) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=409, detail=str(exc))


@router.post(
    "/projects",
    response_model=MediaProjectDetail,
    status_code=status.HTTP_201_CREATED,
    summary="创建媒体项目及首个 draft 版本",
)
def create_media_project_route(
    payload: MediaProjectCreate,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> MediaProjectDetail:
    if payload.source_task_id is not None:
        source_task = db.get(Task, payload.source_task_id)
        if source_task is None:
            raise HTTPException(status_code=404, detail="来源任务不存在")
        require_task_access(source_task.created_by_id, current_user)
    try:
        project, _ = create_media_project(
            db,
            title=payload.title,
            brief=payload.brief,
            target_platforms=payload.target_platforms,
            deadline_at=payload.deadline_at,
            source_task_id=payload.source_task_id,
            manifest=payload.manifest,
            user_id=current_user.id,
            timezone_name=settings.task_number_timezone,
        )
        db.commit()
    except MediaProjectNumberExhaustedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="媒体数据违反数据库约束") from exc
    return _project_detail(db, project)


@router.get("/projects", response_model=MediaProjectListResponse)
def list_media_projects(
    db: SessionDep,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MediaProjectListResponse:
    conditions = []
    if not _is_privileged(current_user):
        conditions.append(
            or_(
                MediaProject.owner_id == current_user.id,
                MediaProject.created_by_id == current_user.id,
            )
        )
    total = db.scalar(select(func.count()).select_from(MediaProject).where(*conditions)) or 0
    rows = db.scalars(
        select(MediaProject)
        .where(*conditions)
        .order_by(MediaProject.created_at.desc(), MediaProject.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return MediaProjectListResponse(
        items=[MediaProjectRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/projects/{project_id}", response_model=MediaProjectDetail)
def get_media_project(
    project_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaProjectDetail:
    project = _get_project(db, project_id, current_user)
    return _project_detail(db, project)


@router.get("/projects/{project_id}/versions", response_model=MediaVersionListResponse)
def list_media_versions(
    project_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MediaVersionListResponse:
    project = _get_project(db, project_id, current_user)
    total = (
        db.scalar(
            select(func.count())
            .select_from(MediaVersion)
            .where(MediaVersion.project_id == project.id)
        )
        or 0
    )
    rows = db.scalars(
        select(MediaVersion)
        .where(MediaVersion.project_id == project.id)
        .order_by(MediaVersion.version_no.desc(), MediaVersion.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return MediaVersionListResponse(
        items=[MediaVersionRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/projects/{project_id}/versions",
    response_model=MediaVersionRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建新 draft 版本并使旧批准失效",
)
def create_media_version_route(
    project_id: UUID,
    payload: MediaVersionCreate,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaVersionRead:
    project = _get_project(db, project_id, current_user, lock=True)
    try:
        version = create_media_version(
            db,
            project=project,
            manifest=payload.manifest,
            user_id=current_user.id,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="媒体数据违反数据库约束") from exc
    return MediaVersionRead.model_validate(version)


@router.get("/versions/{version_id}", response_model=MediaVersionRead)
def get_media_version(
    version_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaVersionRead:
    return MediaVersionRead.model_validate(_get_version(db, version_id, current_user))


@router.post(
    "/workflow-runs",
    response_model=MediaWorkflowRunRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建媒体工作流运行（自动创建关联 Task/日志）",
)
def create_media_workflow_run(
    payload: MediaWorkflowRunCreate,
    response: Response,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> MediaWorkflowRun:
    project = _get_project(db, payload.project_id, current_user)
    if payload.version_id is not None:
        version = _get_version(db, payload.version_id, current_user)
        if version.project_id != project.id:
            raise HTTPException(status_code=409, detail="版本不属于该项目")
    else:
        version = db.scalar(
            select(MediaVersion).where(
                MediaVersion.project_id == project.id, MediaVersion.is_current.is_(True)
            )
        )
        if version is None:
            raise HTTPException(status_code=409, detail="媒体项目没有当前版本")
    try:
        run, created = create_workflow_run(
            db,
            project=project,
            version=version,
            workflow_code=payload.workflow_code,
            idempotency_key=payload.idempotency_key,
            max_retries=payload.max_retries,
            timeout_at=payload.timeout_at,
            user_id=current_user.id,
            timezone_name=settings.task_number_timezone,
        )
        db.commit()
    except MediaIdempotencyConflictError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except TaskNumberExhaustedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="媒体数据违反数据库约束") from exc
    if not created:
        response.status_code = status.HTTP_200_OK
    return run


@router.get("/workflow-runs", response_model=MediaWorkflowRunListResponse)
def list_media_workflow_runs(
    db: SessionDep,
    current_user: CurrentUser,
    workflow_code: WorkflowCode | None = None,
    project_id: UUID | None = None,
    version_id: UUID | None = None,
    run_status: Annotated[WorkflowRunStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MediaWorkflowRunListResponse:
    project_ids = select(MediaProject.id)
    if not _is_privileged(current_user):
        project_ids = project_ids.where(
            or_(
                MediaProject.owner_id == current_user.id,
                MediaProject.created_by_id == current_user.id,
            )
        )
    conditions = [MediaWorkflowRun.project_id.in_(project_ids)]
    if workflow_code is not None:
        conditions.append(MediaWorkflowRun.workflow_code == workflow_code)
    if project_id is not None:
        conditions.append(MediaWorkflowRun.project_id == project_id)
    if version_id is not None:
        conditions.append(MediaWorkflowRun.version_id == version_id)
    if run_status is not None:
        conditions.append(MediaWorkflowRun.status == run_status)
    total = db.scalar(select(func.count()).select_from(MediaWorkflowRun).where(*conditions)) or 0
    rows = db.scalars(
        select(MediaWorkflowRun)
        .where(*conditions)
        .order_by(MediaWorkflowRun.created_at.desc(), MediaWorkflowRun.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return MediaWorkflowRunListResponse(
        items=[MediaWorkflowRunRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/workflow-runs/{run_id}", response_model=MediaWorkflowRunRead)
def get_media_workflow_run(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _get_workflow_run(db, run_id, current_user)


@router.get("/workflow-runs/{run_id}/logs", response_model=TaskLogListResponse)
def get_media_workflow_run_logs(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    level: LogLevel | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskLogListResponse:
    run = _get_workflow_run(db, run_id, current_user)
    if run.task_id is None:
        raise HTTPException(status_code=409, detail="媒体工作流尚无关联任务")
    return query_logs(
        db,
        current_user,
        task_id=run.task_id,
        level=level,
        limit=limit,
        offset=offset,
    )


def _transition_route(
    db: Session,
    current_user: User,
    run_id: UUID,
    action: str,
    *,
    output_summary: dict[str, object] | None = None,
    cost_usd: Decimal | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> MediaWorkflowRun:
    run = _get_workflow_run(db, run_id, current_user, lock=True)
    try:
        updated = transition_workflow_run(
            db,
            run=run,
            action=action,
            user_id=current_user.id,
            output_summary=output_summary,
            cost_usd=cost_usd,
            error_code=error_code,
            error_message=error_message,
        )
        db.commit()
    except MediaWorkflowStateError as exc:
        raise _state_error(db, exc) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="媒体数据违反数据库约束") from exc
    return updated


@router.post("/workflow-runs/{run_id}/start", response_model=MediaWorkflowRunRead)
def start_media_workflow_run(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(db, current_user, run_id, "start")


@router.post("/workflow-runs/{run_id}/complete", response_model=MediaWorkflowRunRead)
def complete_media_workflow_run(
    run_id: UUID,
    payload: WorkflowRunCompleteRequest,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(
        db,
        current_user,
        run_id,
        "succeed",
        output_summary=payload.output_summary,
        cost_usd=payload.cost_usd,
    )


@router.post("/workflow-runs/{run_id}/fail", response_model=MediaWorkflowRunRead)
def fail_media_workflow_run(
    run_id: UUID,
    payload: WorkflowRunFailRequest,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(
        db,
        current_user,
        run_id,
        "fail",
        error_code=payload.error_code,
        error_message=payload.error_message,
    )


@router.post("/workflow-runs/{run_id}/timeout", response_model=MediaWorkflowRunRead)
def timeout_media_workflow_run(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(db, current_user, run_id, "timeout")


@router.post("/workflow-runs/{run_id}/cancel", response_model=MediaWorkflowRunRead)
def cancel_media_workflow_run(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(db, current_user, run_id, "cancel")


@router.post("/workflow-runs/{run_id}/retry", response_model=MediaWorkflowRunRead)
def retry_media_workflow_run(
    run_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
) -> MediaWorkflowRun:
    return _transition_route(db, current_user, run_id, "retry")
