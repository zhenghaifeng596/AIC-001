from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from ai_company import worker
from ai_company.db.enums import TaskStatus
from ai_company.db.models import Task, TaskLog
from ai_company.db.session import create_session_factory
from ai_company.services.tasks import add_task_log

pytestmark = pytest.mark.integration


def _test_database_url() -> str:
    value = os.environ.get("AI_COMPANY_TEST_DATABASE_URL")
    if not value:
        pytest.skip("需要已迁移的隔离 PostgreSQL 测试库")
    parsed = make_url(value)
    if parsed.drivername not in {"postgresql+psycopg", "postgresql"}:
        pytest.fail("A2 worker tests must use PostgreSQL")
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.fail("A2 worker tests must use a database ending in _test")
    return value


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    selected = create_engine(_test_database_url(), pool_pre_ping=True)
    try:
        with selected.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
        yield selected
    finally:
        selected.dispose()


@pytest.fixture(autouse=True)
def clean_test_database(engine: Engine) -> Iterator[None]:
    """Clear only the isolated A2 *_test database before/after each test."""

    tables = [name for name in inspect(engine).get_table_names() if name != "alembic_version"]
    statement = (
        "TRUNCATE TABLE " + ", ".join(f'"{name}"' for name in tables) + " RESTART IDENTITY CASCADE"
    )
    with engine.begin() as connection:
        connection.execute(text(statement))
    try:
        yield
    finally:
        with engine.begin() as connection:
            connection.execute(text(statement))


@pytest.fixture
def sessions(engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(engine)


def _create_task(
    sessions: sessionmaker[Session],
    *,
    number: int,
    status: TaskStatus = TaskStatus.assigned,
    payload: dict[str, object] | None = None,
) -> Task:
    with sessions() as db:
        task = Task(
            task_number=f"TASK-20261229-{number:04d}",
            title=f"A2 worker test {number}",
            description="isolated A2 single-worker test task (zero model calls)",
            status=status,
            input_data=({"a2_worker_test": payload} if payload is not None else {}),
            cost_limit_usd=Decimal("0"),
            max_model_calls=1,
        )
        db.add(task)
        db.flush()
        add_task_log(
            db,
            task_id=task.id,
            event_type="task.created",
            message="A2 isolation test created the task",
            to_status=status,
            details={"source": "pytest_a2_worker"},
        )
        db.commit()
        return task


def _logs(sessions: sessionmaker[Session], task_id) -> list[TaskLog]:
    with sessions() as db:
        return list(
            db.scalars(select(TaskLog).where(TaskLog.task_id == task_id).order_by(TaskLog.id)).all()
        )


def test_success_flow_status_and_tasklog(sessions):
    task = _create_task(
        sessions,
        number=1,
        payload={"mode": "echo", "message": "A2 minimal loop works"},
    )
    outcome = worker.run_worker_once(sessions, worker_id="test-success-worker")
    assert outcome is not None
    assert outcome.task_id == task.id
    assert outcome.status == "completed"
    assert outcome.worker_id == "test-success-worker"

    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status is TaskStatus.completed
        assert saved.started_at is not None
        assert saved.completed_at is not None
        assert saved.last_error is None
        assert saved.result_summary is not None
        assert saved.output_data["a2_worker_test"]["mode"] == "echo"
        assert saved.output_data["a2_worker_test"]["echo"] == "A2 minimal loop works"

    logs = _logs(sessions, task.id)
    assert [log.event_type for log in logs] == [
        "task.created",
        "worker.task_claimed",
        "worker.task_started",
        "worker.task_completed",
    ]
    assert all(log.task_id == task.id for log in logs)
    claimed, started, completed = logs[1:]
    assert claimed.from_status is TaskStatus.assigned
    assert claimed.to_status is TaskStatus.running
    assert started.from_status is None and started.to_status is None
    assert completed.from_status is TaskStatus.running
    assert completed.to_status is TaskStatus.completed
    assert {log.details["worker_id"] for log in logs[1:]} == {"test-success-worker"}
    assert len({log.details["claim_id"] for log in logs[1:]}) == 1
    assert completed.duration_ms is not None and completed.duration_ms >= 0
    assert worker.run_worker_once(sessions, worker_id="test-success-worker") is None
    assert len(_logs(sessions, task.id)) == 4


def test_failure_flow_status_and_tasklog(sessions):
    task = _create_task(
        sessions,
        number=2,
        payload={"mode": "echo", "message": "deliberate failure", "should_fail": True},
    )
    outcome = worker.run_worker_once(sessions, worker_id="test-failure-worker")
    assert outcome is not None
    assert outcome.task_id == task.id
    assert outcome.status == "failed"

    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status is TaskStatus.failed
        assert saved.completed_at is not None
        assert saved.last_error is not None
        assert "deliberate A2 failure requested" in saved.last_error
        assert saved.output_data == {}
        assert saved.retry_count == 0

    logs = _logs(sessions, task.id)
    assert [log.event_type for log in logs] == [
        "task.created",
        "worker.task_claimed",
        "worker.task_started",
        "worker.task_failed",
    ]
    assert logs[-1].level == "error"
    assert logs[-1].from_status is TaskStatus.running
    assert logs[-1].to_status is TaskStatus.failed
    assert all(log.task_id == task.id for log in logs)
    assert len({log.details["claim_id"] for log in logs[1:]}) == 1


def test_worker_ignores_unmarked_and_not_ready_tasks(sessions):
    plain = _create_task(sessions, number=3, payload=None)
    pending = _create_task(
        sessions,
        number=4,
        status=TaskStatus.pending,
        payload={"mode": "echo", "message": "not assigned"},
    )
    assert worker.run_worker_once(sessions, worker_id="test-filter-worker") is None
    with sessions() as db:
        assert db.get(Task, plain.id).status is TaskStatus.assigned
        assert db.get(Task, pending.id).status is TaskStatus.pending
    assert all(log.event_type == "task.created" for log in _logs(sessions, plain.id))
    assert all(log.event_type == "task.created" for log in _logs(sessions, pending.id))


def test_concurrent_claim_same_task_only_one_wins(sessions):
    task = _create_task(sessions, number=5, payload={"mode": "echo", "message": "race"})
    start = threading.Barrier(8)
    worker_count = 8

    def attempt(index: int):
        start.wait()
        return worker.claim_next_task(sessions, worker_id=f"race-worker-{index}")

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(attempt, range(worker_count)))

    winners = [result for result in results if result is not None]
    assert len(winners) == 1
    assert winners[0].task_id == task.id
    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status is TaskStatus.running
    logs = _logs(sessions, task.id)
    assert sum(log.event_type == "worker.task_claimed" for log in logs) == 1
    assert sum(log.event_type == "worker.task_started" for log in logs) == 1


def test_claim_transaction_rollback_leaves_no_partial_state(sessions, monkeypatch):
    task = _create_task(sessions, number=6, payload={"mode": "echo", "message": "rollback"})
    initial_logs = _logs(sessions, task.id)

    def fail_claim_log(*args, **kwargs):
        raise RuntimeError("injected claim TaskLog failure")

    monkeypatch.setattr(worker, "add_task_log", fail_claim_log)
    with pytest.raises(RuntimeError, match="injected claim"):
        worker.claim_next_task(sessions, worker_id="rollback-worker")

    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status is TaskStatus.assigned
        assert saved.started_at is None
    assert [log.id for log in _logs(sessions, task.id)] == [log.id for log in initial_logs]


def test_completion_transaction_rollback_leaves_running_not_completed(sessions, monkeypatch):
    task = _create_task(
        sessions, number=7, payload={"mode": "echo", "message": "complete rollback"}
    )
    original_add_log = worker.add_task_log

    def fail_completion_log(*args, **kwargs):
        if kwargs.get("event_type") == "worker.task_completed":
            raise RuntimeError("injected completion TaskLog failure")
        return original_add_log(*args, **kwargs)

    monkeypatch.setattr(worker, "add_task_log", fail_completion_log)
    with pytest.raises(worker.WorkerFinalizationError):
        worker.run_worker_once(sessions, worker_id="completion-rollback-worker")

    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status is TaskStatus.running
        assert saved.completed_at is None
        assert saved.output_data == {}
    logs = _logs(sessions, task.id)
    assert [log.event_type for log in logs] == [
        "task.created",
        "worker.task_claimed",
        "worker.task_started",
    ]


def test_task_and_tasklog_status_correspond_after_success(sessions):
    task = _create_task(sessions, number=8, payload={"mode": "echo", "message": "consistent"})
    outcome = worker.run_worker_once(sessions, worker_id="consistency-worker")
    assert outcome is not None
    logs = _logs(sessions, task.id)
    transitions = [
        (
            log.event_type,
            log.from_status.value if log.from_status else None,
            log.to_status.value if log.to_status else None,
        )
        for log in logs
    ]
    assert transitions[-1] == ("worker.task_completed", "running", "completed")
    assert all(log.task_id == task.id for log in logs)
    with sessions() as db:
        saved = db.get(Task, task.id)
        assert saved is not None
        assert saved.status.value == transitions[-1][2]
