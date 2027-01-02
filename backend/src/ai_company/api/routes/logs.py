from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_company.api.deps import CurrentUser, SessionDep, require_task_access
from ai_company.db.models import Task, TaskLog, User
from ai_company.schemas.logs import LogLevel, TaskLogListResponse, TaskLogRead

router = APIRouter(prefix="/logs", tags=["logs"])


def query_logs(
    db: Session,
    current_user: User,
    *,
    task_id: UUID | None,
    level: LogLevel | None,
    limit: int,
    offset: int,
) -> TaskLogListResponse:
    if task_id is not None:
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        require_task_access(task.created_by_id, current_user)

    statement = select(TaskLog)
    if current_user.role not in {"founder", "admin"}:
        owned_task_ids = select(Task.id).where(Task.created_by_id == current_user.id)
        statement = statement.where(TaskLog.task_id.in_(owned_task_ids))
    if task_id is not None:
        statement = statement.where(TaskLog.task_id == task_id)
    if level is not None:
        statement = statement.where(TaskLog.level == level)

    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.scalars(statement.order_by(TaskLog.id.asc()).limit(limit).offset(offset)).all()
    return TaskLogListResponse(
        items=[TaskLogRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("", response_model=TaskLogListResponse)
def list_logs(
    db: SessionDep,
    current_user: CurrentUser,
    task_id: UUID | None = None,
    level: LogLevel | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskLogListResponse:
    return query_logs(
        db,
        current_user,
        task_id=task_id,
        level=level,
        limit=limit,
        offset=offset,
    )
