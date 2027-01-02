from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ai_company.db.enums import MediaVersionStatus, TaskStatus
from ai_company.db.models import (
    MediaApproval,
    MediaProject,
    MediaVersion,
    MediaWorkflowRun,
    Task,
)
from ai_company.services.tasks import add_task_log, next_task_number, task_number_date


class MediaProjectNumberExhaustedError(ValueError):
    """The current day's four-digit media project sequence is exhausted."""


class MediaWorkflowStateError(ValueError):
    """The requested workflow-run lifecycle action is not allowed."""


class MediaIdempotencyConflictError(ValueError):
    """An idempotency key was previously used for a different media request."""


WORKFLOW_RUN_TASK_STATUS: dict[str, TaskStatus] = {
    "queued": TaskStatus.pending,
    "running": TaskStatus.running,
    "succeeded": TaskStatus.completed,
    "failed": TaskStatus.failed,
    "timed_out": TaskStatus.failed,
    "cancelled": TaskStatus.cancelled,
}

WORKFLOW_TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    "start": (frozenset({"queued"}), "running"),
    "succeed": (frozenset({"running"}), "succeeded"),
    "fail": (frozenset({"running"}), "failed"),
    "timeout": (frozenset({"running"}), "timed_out"),
    "cancel": (frozenset({"queued", "running"}), "cancelled"),
    "retry": (frozenset({"failed", "timed_out"}), "queued"),
}

WORKFLOW_EVENT_TYPES = {
    "start": "media.workflow_run.started",
    "succeed": "media.workflow_run.succeeded",
    "fail": "media.workflow_run.failed",
    "timeout": "media.workflow_run.timed_out",
    "cancel": "media.workflow_run.cancelled",
    "retry": "media.workflow_run.retry_queued",
}

RUN_ACTION_LABELS = {
    "start": "开始运行",
    "succeed": "运行成功",
    "fail": "运行失败",
    "timeout": "运行超时",
    "cancel": "取消运行",
    "retry": "重新排队",
}


def canonical_json_bytes(payload: object) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def manifest_sha256(manifest: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json_bytes(manifest)).hexdigest()


def next_media_project_number(db: Session, timezone_name: str) -> str:
    """Allocate a per-day media project number while holding a transaction lock."""

    day = task_number_date(timezone_name)
    prefix = f"MEDIA-{day:%Y%m%d}-"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": f"media-project-number:{day.isoformat()}"},
    )
    latest = db.scalar(
        select(func.max(MediaProject.project_number)).where(
            MediaProject.project_number.like(f"{prefix}%")
        )
    )
    sequence = int(latest[-4:]) + 1 if latest else 1
    if sequence > 9999:
        raise MediaProjectNumberExhaustedError("当天的媒体项目编号已用尽")
    return f"MEDIA-{day:%Y%m%d}-{sequence:04d}"


def create_media_project(
    db: Session,
    *,
    title: str,
    brief: str,
    target_platforms: list[str],
    deadline_at: datetime | None,
    source_task_id: UUID | None,
    manifest: dict[str, Any],
    user_id: UUID,
    timezone_name: str,
) -> tuple[MediaProject, MediaVersion]:
    number = next_media_project_number(db, timezone_name)
    project = MediaProject(
        project_number=number,
        title=title,
        brief=brief,
        source_task_id=source_task_id,
        owner_id=user_id,
        created_by_id=user_id,
        target_platforms=target_platforms,
        deadline_at=deadline_at,
    )
    db.add(project)
    db.flush()
    version = MediaVersion(
        project_id=project.id,
        version_no=1,
        status=MediaVersionStatus.draft,
        manifest=manifest,
        manifest_sha256=manifest_sha256(manifest),
        is_current=True,
        created_by_id=user_id,
    )
    db.add(version)
    db.flush()
    return project, version


def create_media_version(
    db: Session,
    *,
    project: MediaProject,
    manifest: dict[str, Any],
    user_id: UUID,
    now: datetime | None = None,
) -> MediaVersion:
    """Create a new current draft and invalidate pending/approved old approvals.

    The caller must hold a row lock on the project (``with_for_update``). This keeps
    version numbers and the single-current-version invariant consistent in a race.
    """

    timestamp = now or datetime.now(UTC)
    versions = db.scalars(
        select(MediaVersion)
        .where(MediaVersion.project_id == project.id)
        .order_by(MediaVersion.version_no)
    ).all()
    current = next((version for version in versions if version.is_current), None)
    for version in versions:
        if version.is_current:
            version.is_current = False

    approvals = db.scalars(
        select(MediaApproval).where(
            MediaApproval.project_id == project.id,
            MediaApproval.status.in_(("pending", "approved")),
        )
    ).all()
    for approval in approvals:
        approval.status = "revoked"
        approval.revoked_at = timestamp
        approval.revoked_reason = "new_media_version"

    db.flush()
    next_no = max((version.version_no for version in versions), default=0) + 1
    version = MediaVersion(
        project_id=project.id,
        version_no=next_no,
        parent_version_id=current.id if current is not None else None,
        status=MediaVersionStatus.draft,
        manifest=manifest,
        manifest_sha256=manifest_sha256(manifest),
        is_current=True,
        created_by_id=user_id,
    )
    db.add(version)
    db.flush()
    project.updated_at = timestamp
    return version


def _workflow_input_digest(
    *,
    workflow_code: str,
    project_id: UUID,
    version_id: UUID | None,
    max_retries: int,
    timeout_at: datetime | None,
) -> str:
    return hashlib.sha256(
        canonical_json_bytes(
            {
                "workflow_code": workflow_code,
                "project_id": str(project_id),
                "version_id": str(version_id) if version_id else None,
                "max_retries": max_retries,
                "timeout_at": timeout_at.isoformat() if timeout_at else None,
            }
        )
    ).hexdigest()


def create_workflow_run(
    db: Session,
    *,
    project: MediaProject,
    version: MediaVersion | None,
    workflow_code: str,
    idempotency_key: str,
    max_retries: int,
    timeout_at: datetime | None,
    user_id: UUID,
    timezone_name: str,
) -> tuple[MediaWorkflowRun, bool]:
    """Create a queued workflow run and its linked Task/TaskLog.

    Returns ``(run, created)``. A repeated idempotency key with the same input
    returns the existing run; reuse for different input raises a conflict.
    """

    existing = db.scalar(
        select(MediaWorkflowRun).where(MediaWorkflowRun.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if (
            existing.project_id != project.id
            or existing.version_id != (version.id if version else None)
            or existing.workflow_code != workflow_code
            or existing.max_retries != max_retries
            or existing.timeout_at != timeout_at
        ):
            raise MediaIdempotencyConflictError("幂等键已被不同的媒体工作流输入使用")
        return existing, False

    input_digest = _workflow_input_digest(
        workflow_code=workflow_code,
        project_id=project.id,
        version_id=version.id if version else None,
        max_retries=max_retries,
        timeout_at=timeout_at,
    )
    # V2: create the Task first, then INSERT the run with task_id already set.
    # Never insert task_id=NULL and update the link later.
    run_id = uuid4()
    task_number = next_task_number(db, timezone_name)
    task = Task(
        task_number=task_number,
        title=f"{workflow_code} {project.title}"[:240],
        description="V3 媒体工作流任务（由 /media/workflow-runs 创建）",
        priority=3,
        created_by_id=user_id,
        status=TaskStatus.pending,
        max_retries=max_retries,
        input_data={
            "media_workflow_run_id": str(run_id),
            "workflow_code": workflow_code,
            "project_id": str(project.id),
            "version_id": str(version.id) if version else None,
        },
        extra_data={"domain": "media_workflow"},
    )
    db.add(task)
    db.flush()
    run = MediaWorkflowRun(
        id=run_id,
        task_id=task.id,
        workflow_code=workflow_code,
        project_id=project.id,
        version_id=version.id if version else None,
        idempotency_key=idempotency_key,
        input_sha256=input_digest,
        max_retries=max_retries,
        timeout_at=timeout_at,
        status="queued",
    )
    db.add(run)
    db.flush()
    add_task_log(
        db,
        task_id=task.id,
        event_type="media.workflow_run.created",
        message=f"{workflow_code} 媒体工作流已创建",
        to_status=TaskStatus.pending,
        details={
            "media_workflow_run_id": str(run.id),
            "workflow_code": workflow_code,
            "project_id": str(project.id),
            "version_id": str(version.id) if version else None,
            "status": "queued",
            "created_by_id": str(user_id),
        },
    )
    db.flush()
    return run, True


def _set_task_lifecycle(
    db: Session,
    *,
    run: MediaWorkflowRun,
    action: str,
    old_run_status: str,
    new_run_status: str,
    user_id: UUID,
    now: datetime,
    output_summary: dict[str, Any] | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    if run.task_id is None:
        return
    # The transition route holds the workflow-run row lock; take the Task row
    # lock next so a concurrent generic Task PATCH cannot race a status update.
    task = db.scalar(select(Task).where(Task.id == run.task_id).with_for_update())
    if task is None:
        return
    old_task_status = task.status
    task.status = WORKFLOW_RUN_TASK_STATUS[new_run_status]
    if action == "start":
        task.started_at = now
        task.completed_at = None
        task.last_error = None
    elif action == "succeed":
        task.completed_at = now
        task.output_data = output_summary or {}
        task.result_summary = "媒体工作流已完成"
        task.last_error = None
    elif action in {"fail", "timeout"}:
        task.completed_at = now
        task.last_error = ": ".join(part for part in (error_code, error_message) if part)
    elif action == "cancel":
        task.completed_at = now
        task.last_error = "媒体工作流已取消"
    elif action == "retry":
        task.completed_at = None
        task.started_at = None
        task.last_error = None
    add_task_log(
        db,
        task_id=task.id,
        event_type=WORKFLOW_EVENT_TYPES[action],
        message=f"{run.workflow_code} 工作流{run_action_label(action)}",
        from_status=old_task_status,
        to_status=task.status,
        details={
            "media_workflow_run_id": str(run.id),
            "workflow_code": run.workflow_code,
            "old_run_status": old_run_status,
            "new_run_status": new_run_status,
            "attempt_count": run.attempt_count,
            "changed_by_id": str(user_id),
            "output_summary": output_summary or {},
            "error_code": error_code,
        },
    )


def run_action_label(action: str) -> str:
    return RUN_ACTION_LABELS.get(action, action)


def transition_workflow_run(
    db: Session,
    *,
    run: MediaWorkflowRun,
    action: str,
    user_id: UUID,
    output_summary: dict[str, Any] | None = None,
    cost_usd: Decimal | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    now: datetime | None = None,
) -> MediaWorkflowRun:
    if action not in WORKFLOW_TRANSITIONS:
        raise MediaWorkflowStateError("未知的工作流状态操作")
    allowed_from, new_status = WORKFLOW_TRANSITIONS[action]
    if run.status not in allowed_from:
        raise MediaWorkflowStateError(f"工作流状态 {run.status} 不能执行 {action}")
    if action == "retry" and run.attempt_count > run.max_retries:
        raise MediaWorkflowStateError("工作流重试次数已达上限")

    timestamp = now or datetime.now(UTC)
    old_status = run.status
    if action == "start":
        run.attempt_count += 1
        run.started_at = timestamp
        run.finished_at = None
        run.error_code = None
        run.error_message = None
    elif action == "succeed":
        run.finished_at = timestamp
        run.output_summary = output_summary or {}
        run.cost_usd = cost_usd or Decimal("0")
        run.error_code = None
        run.error_message = None
    elif action == "fail":
        run.finished_at = timestamp
        run.error_code = error_code or "workflow_failed"
        run.error_message = error_message or "媒体工作流失败"
    elif action == "timeout":
        run.finished_at = timestamp
        run.error_code = "workflow_timeout"
        run.error_message = "媒体工作流在时限内未完成"
    elif action == "cancel":
        run.finished_at = timestamp
        run.error_code = "cancelled"
        run.error_message = "媒体工作流被手动取消"
    elif action == "retry":
        run.status = "queued"
        run.finished_at = None
        run.output_summary = {}
        run.error_code = None
        run.error_message = None
    run.status = new_status
    _set_task_lifecycle(
        db,
        run=run,
        action=action,
        old_run_status=old_status,
        new_run_status=new_status,
        user_id=user_id,
        now=timestamp,
        output_summary=output_summary,
        error_code=run.error_code,
        error_message=run.error_message,
    )
    db.flush()
    return run
