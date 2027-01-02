"""A2 minimal single-worker task loop.

Scope is intentionally narrow: one process claims one eligible, explicitly marked
``a2_worker_test`` Task from PostgreSQL, executes a deterministic echo/probe,
and records status + TaskLog. It does not call AI providers, have a lease/heartbeat,
or recover a crashed running Task. No table/schema changes are required.

Allowed Task lifecycle edges used here (matching existing TaskStatus values):
    assigned -> running -> completed
    assigned -> running -> failed
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, sessionmaker

from ai_company.db.enums import TaskStatus
from ai_company.db.models import MediaWorkflowRun, Task
from ai_company.db.session import create_database_engine, create_session_factory
from ai_company.services.tasks import add_task_log

WORKER_TEST_KEY = "a2_worker_test"
TEST_MODE = "echo"
MAX_MESSAGE_CHARS = 2_000


class WorkerTaskError(RuntimeError):
    """A claimed worker-test task cannot be executed."""


class WorkerStateError(RuntimeError):
    """The Task is no longer in the state this worker claimed."""


class WorkerFinalizationError(RuntimeError):
    """Final status/log transaction failed and was rolled back."""


@dataclass(frozen=True)
class WorkerClaim:
    task_id: uuid.UUID
    worker_id: str
    claim_id: str
    claimed_at: datetime


@dataclass(frozen=True)
class WorkerOutcome:
    task_id: uuid.UUID
    worker_id: str
    claim_id: str
    status: str
    message: str


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _validate_worker_id(worker_id: str) -> str:
    value = worker_id.strip()
    if not value or len(value) > 120:
        raise ValueError("worker_id must be 1..120 characters")
    return value


def _claim_statement():
    workflow_managed = exists(
        select(MediaWorkflowRun.id).where(MediaWorkflowRun.task_id == Task.id)
    )
    return (
        select(Task)
        .where(
            Task.status == TaskStatus.assigned,
            Task.parent_task_id.is_(None),
            Task.workflow_id.is_(None),
            ~workflow_managed,
            func.jsonb_exists(Task.input_data, WORKER_TEST_KEY),
        )
        .order_by(Task.created_at.asc(), Task.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )


def claim_next_task(
    session_factory: sessionmaker[Session], *, worker_id: str
) -> WorkerClaim | None:
    """Atomically claim one eligible Task, changing assigned -> running.

    The row lock, status change and claim/start TaskLog rows are committed in
    one transaction. On any failure the transaction is rolled back; no partial
    running state is left behind.
    """

    worker_id = _validate_worker_id(worker_id)
    claim_id = uuid.uuid4().hex
    now = _utc_now()
    with session_factory() as db:
        try:
            task = db.scalar(_claim_statement())
            if task is None:
                return None
            # The query and row lock guarantee this; assert the invariant rather
            # than allowing an accidental transition from any other state.
            if task.status is not TaskStatus.assigned:
                raise WorkerStateError(f"task is not assigned (status={task.status.value})")
            previous = task.status
            task.status = TaskStatus.running
            task.started_at = now
            task.completed_at = None
            task.last_error = None
            add_task_log(
                db,
                task_id=task.id,
                event_type="worker.task_claimed",
                message="A2 single worker claimed the task",
                level="info",
                from_status=previous,
                to_status=TaskStatus.running,
                details={
                    "worker_id": worker_id,
                    "claim_id": claim_id,
                    "claim_strategy": "FOR UPDATE SKIP LOCKED",
                },
            )
            add_task_log(
                db,
                task_id=task.id,
                event_type="worker.task_started",
                message="A2 single worker started execution",
                level="info",
                details={"worker_id": worker_id, "claim_id": claim_id},
            )
            db.commit()
            return WorkerClaim(
                task_id=task.id,
                worker_id=worker_id,
                claim_id=claim_id,
                claimed_at=now,
            )
        except Exception:
            db.rollback()
            raise


def _execute_worker_test(input_data: dict[str, Any], *, worker_id: str) -> dict[str, Any]:
    """Deterministic, zero-cost A2 test executor (never calls a model)."""

    spec = input_data.get(WORKER_TEST_KEY)
    if not isinstance(spec, dict):
        raise WorkerTaskError("missing a2_worker_test object")
    if spec.get("mode") != TEST_MODE:
        raise WorkerTaskError("unsupported a2_worker_test mode")
    message = spec.get("message")
    if not isinstance(message, str) or not message or len(message) > MAX_MESSAGE_CHARS:
        raise WorkerTaskError("a2_worker_test.message must be 1..2000 characters")
    if spec.get("should_fail") is True:
        raise WorkerTaskError("deliberate A2 failure requested by test payload")
    return {
        "mode": TEST_MODE,
        "echo": message,
        "worker_id": worker_id,
        "processed_at": _utc_now().isoformat(),
    }


def _finish_task(
    session_factory: sessionmaker[Session],
    claim: WorkerClaim,
    *,
    success: bool,
    result: dict[str, Any] | None,
    error_message: str | None,
    duration_ms: int,
) -> WorkerOutcome:
    """Apply one terminal transition + TaskLog in a single transaction."""

    with session_factory() as db:
        try:
            task = db.scalar(select(Task).where(Task.id == claim.task_id).with_for_update())
            if task is None:
                raise WorkerStateError("claimed task no longer exists")
            if task.status is not TaskStatus.running:
                raise WorkerStateError(f"task is not running (status={task.status.value})")
            now = _utc_now()
            if success:
                task.status = TaskStatus.completed
                task.completed_at = now
                task.last_error = None
                result = result or {}
                task.output_data = {**task.output_data, WORKER_TEST_KEY: result}
                task.result_summary = (
                    f"A2 worker echo completed for {claim.worker_id}: {result.get('echo', '')}"
                )[:2_000]
                add_task_log(
                    db,
                    task_id=task.id,
                    event_type="worker.task_completed",
                    message="A2 single worker completed the task",
                    level="info",
                    from_status=TaskStatus.running,
                    to_status=TaskStatus.completed,
                    details={
                        "worker_id": claim.worker_id,
                        "claim_id": claim.claim_id,
                        "result": result,
                        "duration_ms": duration_ms,
                    },
                    duration_ms=duration_ms,
                )
                outcome_message = "completed"
            else:
                task.status = TaskStatus.failed
                task.completed_at = now
                task.last_error = (error_message or "A2 worker task failed")[:2_000]
                add_task_log(
                    db,
                    task_id=task.id,
                    event_type="worker.task_failed",
                    message=error_message or "A2 worker task failed",
                    level="error",
                    from_status=TaskStatus.running,
                    to_status=TaskStatus.failed,
                    details={
                        "worker_id": claim.worker_id,
                        "claim_id": claim.claim_id,
                        "error_type": "worker_task_error",
                        "duration_ms": duration_ms,
                    },
                    duration_ms=duration_ms,
                )
                outcome_message = "failed"
            db.commit()
            return WorkerOutcome(
                task_id=task.id,
                worker_id=claim.worker_id,
                claim_id=claim.claim_id,
                status=task.status.value,
                message=outcome_message,
            )
        except Exception as exc:
            db.rollback()
            raise WorkerFinalizationError("terminal task update was rolled back") from exc


def execute_claimed_task(
    session_factory: sessionmaker[Session], claim: WorkerClaim
) -> WorkerOutcome:
    """Execute a successfully claimed deterministic test task.

    Execution failures are recorded as a failed Task (not hidden). Unexpected
    terminal-transaction failures are rolled back and raised; the Task then
    remains ``running`` with no false completion record.
    """

    with session_factory() as db:
        task = db.get(Task, claim.task_id)
        if task is None:
            raise WorkerStateError("claimed task no longer exists")
        if task.status is not TaskStatus.running:
            raise WorkerStateError(f"task is not running (status={task.status.value})")
        input_data = dict(task.input_data)

    started = time.monotonic()
    try:
        result = _execute_worker_test(input_data, worker_id=claim.worker_id)
    except Exception as exc:
        duration_ms = max(0, int((time.monotonic() - started) * 1_000))
        return _finish_task(
            session_factory,
            claim,
            success=False,
            result=None,
            error_message=f"{type(exc).__name__}: {exc}",
            duration_ms=duration_ms,
        )

    duration_ms = max(0, int((time.monotonic() - started) * 1_000))
    return _finish_task(
        session_factory,
        claim,
        success=True,
        result=result,
        error_message=None,
        duration_ms=duration_ms,
    )


def run_worker_once(
    session_factory: sessionmaker[Session], *, worker_id: str
) -> WorkerOutcome | None:
    """Claim and process at most one eligible task; no task -> None."""

    claim = claim_next_task(session_factory, worker_id=worker_id)
    if claim is None:
        return None
    return execute_claimed_task(session_factory, claim)


def run_worker_until_empty(
    session_factory: sessionmaker[Session],
    *,
    worker_id: str,
    max_tasks: int = 1,
) -> list[WorkerOutcome]:
    if max_tasks < 1:
        raise ValueError("max_tasks must be >= 1")
    outcomes: list[WorkerOutcome] = []
    for _ in range(max_tasks):
        outcome = run_worker_once(session_factory, worker_id=worker_id)
        if outcome is None:
            break
        outcomes.append(outcome)
    return outcomes


def _default_worker_id() -> str:
    return f"a2-worker-{socket.gethostname()}-{os.getpid()}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A2 minimal single-worker task loop")
    parser.add_argument("--worker-id", default=_default_worker_id())
    parser.add_argument("--max-tasks", type=int, default=1)
    args = parser.parse_args(argv)
    if args.max_tasks < 1:
        parser.error("--max-tasks must be >= 1")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is required", file=sys.stderr)
        return 2
    engine = create_database_engine(database_url)
    try:
        session_factory = create_session_factory(engine)
        outcomes = run_worker_until_empty(
            session_factory, worker_id=args.worker_id, max_tasks=args.max_tasks
        )
        print(
            json.dumps(
                {
                    "worker_id": args.worker_id,
                    "processed": len(outcomes),
                    "outcomes": [
                        {
                            **asdict(outcome),
                            "task_id": str(outcome.task_id),
                        }
                        for outcome in outcomes
                    ],
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        return 0
    except Exception as exc:
        print(f"worker error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
