from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ai_company.db.enums import TaskStatus
from ai_company.db.models import MediaWorkflowRun, Task, TaskLog
from ai_company.task_numbers import format_task_number


class TaskNumberExhaustedError(ValueError):
    """The current day's four-digit task sequence is exhausted."""


WORKFLOW_TASK_PATCH_ALLOWED_FIELDS = frozenset({"title", "description", "priority", "deadline_at"})


def is_media_workflow_task(db: Session, task_id: UUID) -> bool:
    """Return whether a third-step MediaWorkflowRun points at this Task."""

    return (
        db.scalar(select(MediaWorkflowRun.id).where(MediaWorkflowRun.task_id == task_id).limit(1))
        is not None
    )


def task_number_date(timezone_name: str) -> date:
    return datetime.now(ZoneInfo(timezone_name)).date()


def next_task_number(db: Session, timezone_name: str) -> str:
    """Allocate the next per-day task number while holding a transaction lock."""

    day = task_number_date(timezone_name)
    day_prefix = f"TASK-{day:%Y%m%d}-"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": f"task-number:{day.isoformat()}"},
    )
    latest = db.scalar(
        select(func.max(Task.task_number)).where(Task.task_number.like(f"{day_prefix}%"))
    )
    sequence = int(latest[-4:]) + 1 if latest else 1
    if sequence > 9999:
        raise TaskNumberExhaustedError("当天的任务编号已用尽")
    return format_task_number(day, sequence)


def add_task_log(
    db: Session,
    *,
    task_id: UUID,
    event_type: str,
    message: str,
    level: str = "info",
    agent_id: UUID | None = None,
    from_status: TaskStatus | None = None,
    to_status: TaskStatus | None = None,
    details: dict[str, Any] | None = None,
    duration_ms: int | None = None,
) -> TaskLog:
    log = TaskLog(
        task_id=task_id,
        agent_id=agent_id,
        level=level,
        event_type=event_type,
        message=message,
        from_status=from_status,
        to_status=to_status,
        details=details or {},
        duration_ms=duration_ms,
    )
    db.add(log)
    return log
