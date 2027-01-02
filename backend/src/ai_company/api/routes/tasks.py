from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_company.api.deps import (
    CurrentUser,
    SessionDep,
    SettingsDep,
    require_task_access,
)
from ai_company.api.routes.logs import query_logs
from ai_company.db.enums import TaskStatus
from ai_company.db.models import (
    Agent,
    Department,
    Project,
    Task,
    User,
    Workflow,
)
from ai_company.schemas.logs import LogLevel, TaskLogListResponse
from ai_company.schemas.tasks import (
    TaskCreate,
    TaskListResponse,
    TaskRead,
    TaskUpdate,
)
from ai_company.services.tasks import (
    WORKFLOW_TASK_PATCH_ALLOWED_FIELDS,
    TaskNumberExhaustedError,
    add_task_log,
    is_media_workflow_task,
    next_task_number,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _is_privileged(user: User) -> bool:
    return user.role in {"founder", "admin"}


def _get_accessible_task(
    db: Session,
    task_id: UUID,
    current_user: User,
    *,
    lock: bool = False,
) -> Task:
    if lock:
        task = db.scalar(select(Task).where(Task.id == task_id).with_for_update())
    else:
        task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    require_task_access(task.created_by_id, current_user)
    return task


def _validate_references(
    db: Session,
    data: dict[str, object],
    current_user: User,
    task_id: UUID | None = None,
) -> None:
    references: tuple[
        tuple[str, type[Project] | type[Department] | type[Workflow] | type[Agent], str], ...
    ] = (
        ("project_id", Project, "项目不存在"),
        ("department_id", Department, "部门不存在"),
        ("assigned_agent_id", Agent, "智能体不存在"),
        ("workflow_id", Workflow, "工作流不存在"),
    )
    for field, model, detail in references:
        value = data.get(field)
        if value is not None and db.get(model, value) is None:
            raise HTTPException(status_code=404, detail=detail)
    project_id = data.get("project_id")
    if project_id is not None:
        project = db.get(Project, project_id)
        if (
            project is not None
            and project.owner_id is not None
            and not _is_privileged(current_user)
            and project.owner_id != current_user.id
        ):
            raise HTTPException(status_code=403, detail="无权引用该任务项目")
    parent_id = data.get("parent_task_id")
    if parent_id is not None:
        if parent_id == task_id:
            raise HTTPException(status_code=422, detail="任务不能作为自己的父任务")
        parent = db.get(Task, parent_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="父任务不存在")
        require_task_access(parent.created_by_id, current_user)


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建任务",
)
def create_task(
    payload: TaskCreate,
    db: SessionDep,
    current_user: CurrentUser,
    settings: SettingsDep,
) -> Task:
    data = payload.model_dump()
    _validate_references(db, data, current_user)
    try:
        number = next_task_number(db, settings.task_number_timezone)
        task = Task(
            task_number=number,
            created_by_id=current_user.id,
            status=TaskStatus.pending,
            cost_limit_usd=settings.model_task_budget_usd,
            max_model_calls=settings.model_max_calls_per_task,
            **data,
        )
        db.add(task)
        db.flush()
        add_task_log(
            db,
            task_id=task.id,
            event_type="task.created",
            message="任务已创建",
            to_status=TaskStatus.pending,
            details={"task_number": task.task_number, "created_by_id": str(current_user.id)},
        )
        db.commit()
    except TaskNumberExhaustedError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="任务数据违反数据库约束") from exc
    db.refresh(task)
    return task


@router.get("", response_model=TaskListResponse)
def list_tasks(
    db: SessionDep,
    current_user: CurrentUser,
    task_status: Annotated[TaskStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskListResponse:
    conditions = []
    if not _is_privileged(current_user):
        conditions.append(Task.created_by_id == current_user.id)
    if task_status is not None:
        conditions.append(Task.status == task_status)

    total = db.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0
    rows = db.scalars(
        select(Task)
        .where(*conditions)
        .order_by(Task.created_at.desc(), Task.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return TaskListResponse(
        items=[TaskRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{task_id}", response_model=TaskRead)
def get_task(task_id: UUID, db: SessionDep, current_user: CurrentUser) -> Task:
    return _get_accessible_task(db, task_id, current_user)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    db: SessionDep,
    current_user: CurrentUser,
) -> Task:
    task = _get_accessible_task(db, task_id, current_user, lock=True)
    updates = payload.model_dump(exclude_unset=True)
    if is_media_workflow_task(db, task.id):
        forbidden_fields = sorted(set(updates) - WORKFLOW_TASK_PATCH_ALLOWED_FIELDS)
        if forbidden_fields:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "workflow_managed_task_field_protected",
                    "message": (
                        "媒体工作流关联任务受状态机管理，通用 Task PATCH 只允许修改白名单字段"
                    ),
                    "fields": forbidden_fields,
                    "allowed_fields": sorted(WORKFLOW_TASK_PATCH_ALLOWED_FIELDS),
                },
            )
    _validate_references(db, updates, current_user, task_id=task_id)

    previous = {field: getattr(task, field) for field in updates}
    for field, value in updates.items():
        setattr(task, field, value)
    changed_fields = [field for field in updates if previous[field] != getattr(task, field)]
    if not changed_fields:
        return task

    db.add(task)
    try:
        if "status" in changed_fields:
            add_task_log(
                db,
                task_id=task.id,
                event_type="task.status_changed",
                message=(f"任务状态从 {previous['status'].value} 变更为 {task.status.value}"),
                from_status=previous["status"],
                to_status=task.status,
                details={"changed_by_id": str(current_user.id)},
            )
        non_status_changes = [field for field in changed_fields if field != "status"]
        if non_status_changes:
            add_task_log(
                db,
                task_id=task.id,
                event_type="task.updated",
                message="任务字段已更新",
                details={
                    "changed_fields": non_status_changes,
                    "changed_by_id": str(current_user.id),
                },
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="任务数据违反数据库约束") from exc
    db.refresh(task)
    return task


@router.get("/{task_id}/logs", response_model=TaskLogListResponse)
def get_task_logs(
    task_id: UUID,
    db: SessionDep,
    current_user: CurrentUser,
    level: LogLevel | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskLogListResponse:
    _get_accessible_task(db, task_id, current_user)
    return query_logs(
        db,
        current_user,
        task_id=task_id,
        level=level,
        limit=limit,
        offset=offset,
    )
