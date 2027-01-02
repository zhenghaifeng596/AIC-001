"""D5-7 readiness tests: exception cleanup, bounded concurrency, and API mapping.

These tests use only controlled in-memory fakes and asyncio events.  They do not
connect to a database, call a model provider, start a worker, or send network
requests.  Async cases run through asyncio.run, following the approved D5-7
test plan.
"""

from __future__ import annotations

import asyncio
import gc
import json
import os
import threading
import time
from collections.abc import AsyncIterator, Callable
from concurrent.futures import Future
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4
from weakref import ref

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from ai_company.api.deps import get_db
from ai_company.api.routes import health as health_routes
from ai_company.config import Settings
from ai_company.main import create_app
from ai_company.services import health_probes
from ai_company.services.health_probes import (
    DatabaseReadinessResult,
    WorkerReadinessResult,
)

API = "/api/v1"
WORKER_ID = "d5-7-test-worker"


@pytest.fixture(autouse=True)
def _fresh_readiness_semaphores(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate the per-event-loop limiter cache for every test."""

    monkeypatch.setattr(health_probes, "_readiness_semaphores", {})


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "database_url": "postgresql://d5_7:test@127.0.0.1:1/aic001_a5_test",
        "jwt_secret": "d5-7-readiness-test-secret-" + "x" * 40,
        "model_live_calls_enabled": False,
        "worker_required": False,
        "worker_expected_id": WORKER_ID,
    }
    values.update(overrides)
    return Settings(**values)


class _FakeConnection:
    """Controlled AsyncConnection replacement used by the readiness probe."""

    def __init__(
        self,
        *,
        query_gate: asyncio.Event | None = None,
        close_gate: asyncio.Event | None = None,
        execute_error: BaseException | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.query_gate = query_gate
        self.close_gate = close_gate
        self.execute_error = execute_error
        self.close_error = close_error
        self.query_started = asyncio.Event()
        self.close_started = asyncio.Event()
        self.execute_calls: list[str] = []
        self.close_entered = 0
        self.close_completed = 0
        self.closed = False

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[_FakeConnection]:
        yield self

    async def execute(self, query: str, params: object = None) -> None:
        self.execute_calls.append(query)
        if query == "SELECT 1":
            self.query_started.set()
            if self.query_gate is not None:
                await self.query_gate.wait()
            if self.execute_error is not None:
                raise self.execute_error

    async def close(self) -> None:
        self.close_entered += 1
        self.close_started.set()
        if self.close_gate is not None:
            await self.close_gate.wait()
        if self.close_error is not None:
            raise self.close_error
        self.close_completed += 1
        self.closed = True


class _TrackingSemaphore(asyncio.Semaphore):
    """A real semaphore that records when a caller has to wait for a slot."""

    def __init__(self, value: int) -> None:
        super().__init__(value)
        self.wait_started = asyncio.Event()
        self.active = 0
        self.max_active = 0

    async def acquire(self) -> bool:
        if self.locked():
            self.wait_started.set()
        acquired = await super().acquire()
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        return acquired

    def release(self) -> None:
        self.active -= 1
        super().release()


async def _yield_until(predicate: Callable[[], bool], *, attempts: int = 100) -> None:
    for _ in range(attempts):
        if predicate():
            return
        await asyncio.sleep(0)
    raise AssertionError("condition was not reached within event-loop turns")


def _install_connect(monkeypatch: pytest.MonkeyPatch, *outcomes: object) -> AsyncMock:
    connect = AsyncMock(side_effect=list(outcomes))
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    return connect


async def _db_ok(_: Settings) -> DatabaseReadinessResult:
    return DatabaseReadinessResult(ok=True, reason=None)


class _OsProxy:
    """Delegate os operations while recording descriptor opens/closes."""

    def __init__(
        self,
        real_os: object,
        opened: list[int],
        closed: list[int],
    ) -> None:
        self._real_os = real_os
        self._opened = opened
        self._closed = closed

    def __getattr__(self, name: str) -> object:
        return getattr(self._real_os, name)

    def open(self, *args: object, **kwargs: object) -> int:
        fd = self._real_os.open(*args, **kwargs)  # type: ignore[attr-defined]
        self._opened.append(fd)
        return fd

    def close(self, fd: int) -> None:
        self._closed.append(fd)
        self._real_os.close(fd)  # type: ignore[attr-defined]


def _heartbeat_payload(now: datetime) -> dict[str, object]:
    return {
        "schema_version": 1,
        "state": "running",
        "pid": 4242,
        "worker_id": WORKER_ID,
        "instance_id": str(uuid4()),
        "started_at": (now - timedelta(seconds=10)).isoformat(),
        "last_seen_at": (now - timedelta(seconds=1)).isoformat(),
    }


def _write_heartbeat(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Settings, Path, datetime]:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    root = tmp_path / "trusted-root"
    runtime = root / "runtime"
    a5 = runtime / "a5"
    a5.mkdir(parents=True)
    os.chmod(runtime, 0o700)
    os.chmod(a5, 0o700)
    heartbeat = a5 / "worker_heartbeat.json"
    heartbeat.write_text(json.dumps(_heartbeat_payload(now)), encoding="utf-8")
    os.chmod(heartbeat, 0o600)
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", root)
    return _settings(worker_required=True), heartbeat, now


def test_d5_7_close_success(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = _FakeConnection()
    connect = _install_connect(monkeypatch, conn)

    result = asyncio.run(health_probes.check_database_readiness(_settings()))

    assert result == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 1
    assert conn.close_entered == 1
    assert conn.close_completed == 1
    assert conn.closed is True


def test_d5_7_close_exception_single_call_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = _FakeConnection(close_error=RuntimeError("close-boom"))
    _install_connect(monkeypatch, conn)

    result = asyncio.run(health_probes.check_database_readiness(_settings()))

    assert result.ok is False
    assert result.reason == "database_unavailable"
    assert conn.close_entered == 1
    assert conn.close_completed == 0
    assert conn.closed is False


@pytest.mark.parametrize(
    ("probe_error", "expected_reason"),
    [
        pytest.param(TimeoutError("probe timeout"), "database_timeout", id="timeout-error"),
        pytest.param(
            psycopg.errors.ConnectionTimeout("connection timeout"),
            "database_timeout",
            id="connection-timeout",
        ),
        pytest.param(
            psycopg.errors.QueryCanceled("query canceled"),
            "database_timeout",
            id="query-canceled",
        ),
        pytest.param(
            psycopg.errors.OperationalError("database down"),
            "database_unavailable",
            id="operational-error",
        ),
    ],
)
def test_d5_7_close_exception_preserves_probe_error(
    monkeypatch: pytest.MonkeyPatch,
    probe_error: BaseException,
    expected_reason: str,
) -> None:
    conn = _FakeConnection(
        execute_error=probe_error,
        close_error=RuntimeError("close-boom"),
    )
    _install_connect(monkeypatch, conn)

    result = asyncio.run(health_probes.check_database_readiness(_settings()))

    assert result.ok is False
    assert result.reason == expected_reason
    assert conn.close_entered == 1
    assert conn.close_completed == 0
    assert conn.closed is False


@pytest.mark.parametrize(
    ("connect_error", "expected_reason"),
    [
        pytest.param(
            psycopg.errors.ConnectionTimeout("connect timeout"),
            "database_timeout",
            id="connection-timeout",
        ),
        pytest.param(
            ConnectionRefusedError("connect refused"),
            "database_unavailable",
            id="oserror",
        ),
    ],
)
def test_d5_7_connect_failure_no_close(
    monkeypatch: pytest.MonkeyPatch,
    connect_error: Exception,
    expected_reason: str,
) -> None:
    async def failing_connect(*args: object, **kwargs: object) -> None:
        raise connect_error

    connect = AsyncMock(side_effect=failing_connect)
    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)

    result = asyncio.run(health_probes.check_database_readiness(_settings()))

    assert result.ok is False
    assert result.reason == expected_reason
    assert connect.await_count == 1


def test_d5_7_ready_http_close_failure_is_503(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = _FakeConnection(close_error=RuntimeError("secret-close-marker"))
    _install_connect(monkeypatch, conn)
    settings = _settings(worker_required=False)

    with TestClient(create_app(settings)) as client:
        response = client.get(f"{API}/health/ready")

    assert response.status_code == 503
    assert response.status_code != 500
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"] == {
        "ok": False,
        "reason": "database_unavailable",
    }
    assert body["checks"]["worker"]["state"] == "not_required"
    assert "secret-close-marker" not in response.text
    assert conn.close_entered == 1


def test_d5_7_limit1_close_pending_blocks_second(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = asyncio.Event()
    first_conn = _FakeConnection(close_gate=gate)
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    tracker = _TrackingSemaphore(1)
    monkeypatch.setattr(health_probes, "_readiness_semaphore", lambda limit: tracker)
    settings = _settings(db_readiness_max_concurrent_requests=1)

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = asyncio.create_task(health_probes.check_database_readiness(settings))
        try:
            await asyncio.wait_for(first_conn.close_started.wait(), 1.0)
            second = asyncio.create_task(health_probes.check_database_readiness(settings))
            try:
                await asyncio.wait_for(tracker.wait_started.wait(), 1.0)
                assert connect.await_count == 1
                assert not second.done()
                gate.set()
                return await asyncio.wait_for(asyncio.gather(first, second), 1.5)
            finally:
                gate.set()
                if not second.done():
                    second.cancel()
                    await asyncio.gather(second, return_exceptions=True)
        finally:
            gate.set()

    results = asyncio.run(scenario())

    assert all(result == DatabaseReadinessResult(ok=True, reason=None) for result in results)
    assert connect.await_count == 2
    assert first_conn.close_entered == 1
    assert second_conn.close_entered == 1


def test_d5_7_close_failure_then_slot_reusable(monkeypatch: pytest.MonkeyPatch) -> None:
    first_conn = _FakeConnection(close_error=RuntimeError("close-boom"))
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    settings = _settings(db_readiness_max_concurrent_requests=1)

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = await health_probes.check_database_readiness(settings)
        second = await health_probes.check_database_readiness(settings)
        return first, second

    first, second = asyncio.run(scenario())

    assert first.ok is False
    assert first.reason == "database_unavailable"
    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2
    assert first_conn.close_entered == 1
    assert second_conn.close_entered == 1


def test_d5_7_external_cancel_during_query_closes_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    close_gate = asyncio.Event()
    first_conn = _FakeConnection(query_gate=asyncio.Event(), close_gate=close_gate)
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    tracker = _TrackingSemaphore(1)
    monkeypatch.setattr(health_probes, "_readiness_semaphore", lambda limit: tracker)
    settings = _settings(db_readiness_max_concurrent_requests=1)

    async def scenario() -> DatabaseReadinessResult:
        first_task = asyncio.create_task(
            health_probes.check_database_readiness(settings)
        )
        await asyncio.wait_for(first_conn.query_started.wait(), 1.0)
        first_task.cancel()
        await asyncio.wait_for(first_conn.close_started.wait(), 1.0)

        assert first_conn.close_entered == 1
        assert first_conn.close_completed == 0
        assert first_conn.closed is False
        assert not first_task.done()

        second_task = asyncio.create_task(
            health_probes.check_database_readiness(settings)
        )
        await asyncio.wait_for(tracker.wait_started.wait(), 1.0)
        assert connect.await_count == 1
        assert not second_task.done()
        assert tracker.active == 1
        assert tracker.max_active == 1

        close_gate.set()
        with pytest.raises(asyncio.CancelledError):
            await first_task
        assert first_conn.close_completed == 1
        assert first_conn.closed is True
        return await asyncio.wait_for(second_task, 1.0)

    second = asyncio.run(scenario())

    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2
    assert second_conn.close_entered == 1
    assert second_conn.close_completed == 1
    assert second_conn.closed is True
    assert tracker.max_active == 1
    assert tracker.active == 0


def test_d5_7_external_cancel_during_close(monkeypatch: pytest.MonkeyPatch) -> None:
    first_conn = _FakeConnection(close_gate=asyncio.Event())
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    settings = _settings()

    async def scenario() -> DatabaseReadinessResult:
        task = asyncio.create_task(health_probes.check_database_readiness(settings))
        await asyncio.wait_for(first_conn.close_started.wait(), 1.0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert first_conn.close_entered == 1
        assert first_conn.close_completed == 0
        assert first_conn.closed is False
        return await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )

    second = asyncio.run(scenario())

    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2
    assert second_conn.close_entered == 1


def test_d5_7_cancel_while_waiting_semaphore(monkeypatch: pytest.MonkeyPatch) -> None:
    query_gate = asyncio.Event()
    first_conn = _FakeConnection(query_gate=query_gate)
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    tracker = _TrackingSemaphore(1)
    monkeypatch.setattr(health_probes, "_readiness_semaphore", lambda limit: tracker)
    settings = _settings(db_readiness_max_concurrent_requests=1)

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = asyncio.create_task(health_probes.check_database_readiness(settings))
        await asyncio.wait_for(first_conn.query_started.wait(), 1.0)
        waiter = asyncio.create_task(health_probes.check_database_readiness(settings))
        await asyncio.wait_for(tracker.wait_started.wait(), 1.0)
        assert connect.await_count == 1
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert connect.await_count == 1
        query_gate.set()
        first_result = await asyncio.wait_for(first, 1.0)
        next_result = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        return first_result, next_result

    first_result, next_result = asyncio.run(scenario())

    assert first_result == DatabaseReadinessResult(ok=True, reason=None)
    assert next_result == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2


def test_d5_7_slow_connect_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    hanging = _FakeConnection()
    never = asyncio.Event()
    calls = 0

    async def connect(*args: object, **kwargs: object) -> _FakeConnection:
        nonlocal calls
        calls += 1
        if calls == 1:
            await never.wait()
        return hanging

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    settings = _settings().model_copy(update={"db_readiness_total_timeout_seconds": 0.05})

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        second = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        return first, second

    first, second = asyncio.run(scenario())

    assert first.ok is False
    assert first.reason == "database_timeout"
    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert calls == 2
    assert hanging.close_entered == 1


def test_d5_7_slow_select_timeout_closes_once(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = asyncio.Event()
    first_conn = _FakeConnection(query_gate=gate)
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    settings = _settings().model_copy(update={"db_readiness_total_timeout_seconds": 0.05})

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        second = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        return first, second

    first, second = asyncio.run(scenario())

    assert first.ok is False
    assert first.reason == "database_timeout"
    assert first_conn.close_entered == 1
    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2


def test_d5_7_slow_close_timeout_maps_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = asyncio.Event()
    first_conn = _FakeConnection(close_gate=gate)
    second_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, second_conn)
    settings = _settings().model_copy(update={"db_readiness_total_timeout_seconds": 0.05})

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        first = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        second = await asyncio.wait_for(
            health_probes.check_database_readiness(settings), 1.0
        )
        return first, second

    first, second = asyncio.run(scenario())

    assert first.ok is False
    assert first.reason == "database_timeout"
    assert first_conn.close_entered == 1
    assert second == DatabaseReadinessResult(ok=True, reason=None)
    assert connect.await_count == 2


def test_d5_7_semaphore_concurrency_cap_and_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = asyncio.Event()
    active = 0
    max_active = 0
    connect_calls = 0

    async def connect(*args: object, **kwargs: object) -> _FakeConnection:
        nonlocal active, max_active, connect_calls
        connect_calls += 1
        active += 1
        max_active = max(max_active, active)
        conn = _FakeConnection(close_gate=gate)
        original_close = conn.close

        async def tracked_close() -> None:
            nonlocal active
            try:
                await original_close()
            finally:
                active -= 1

        conn.close = tracked_close  # type: ignore[method-assign]
        return conn

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    settings = _settings(db_readiness_max_concurrent_requests=4)

    async def scenario() -> list[DatabaseReadinessResult]:
        tasks = [
            asyncio.create_task(health_probes.check_database_readiness(settings))
            for _ in range(6)
        ]
        await _yield_until(lambda: connect_calls >= 4)
        await _yield_until(lambda: active >= 4)
        for _ in range(5):
            await asyncio.sleep(0)
        assert connect_calls == 4
        assert max_active == 4
        gate.set()
        return await asyncio.wait_for(asyncio.gather(*tasks), 2.0)

    results = asyncio.run(scenario())

    assert results == [DatabaseReadinessResult(ok=True, reason=None)] * 6
    assert max_active == 4
    assert connect_calls == 6
    assert active == 0


def test_d5_7_semaphore_wait_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    hold = asyncio.Event()
    first_conn = _FakeConnection(query_gate=hold)
    tracker = _TrackingSemaphore(1)
    monkeypatch.setattr(health_probes, "_readiness_semaphore", lambda limit: tracker)
    calls = 0

    async def connect(*args: object, **kwargs: object) -> _FakeConnection:
        nonlocal calls
        calls += 1
        return first_conn

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect)
    base_settings = _settings(db_readiness_max_concurrent_requests=1)
    holder_settings = base_settings.model_copy(
        update={"db_readiness_total_timeout_seconds": 5.0}
    )
    waiter_settings = base_settings.model_copy(
        update={"db_readiness_total_timeout_seconds": 0.05}
    )

    async def scenario() -> tuple[DatabaseReadinessResult, DatabaseReadinessResult]:
        holder = asyncio.create_task(
            health_probes.check_database_readiness(holder_settings)
        )
        await asyncio.wait_for(first_conn.query_started.wait(), 1.0)
        waiter = asyncio.create_task(
            health_probes.check_database_readiness(waiter_settings)
        )
        await asyncio.wait_for(tracker.wait_started.wait(), 1.0)
        waiter_result = await asyncio.wait_for(waiter, 1.0)
        assert calls == 1
        hold.set()
        holder_result = await asyncio.wait_for(holder, 1.0)
        return waiter_result, holder_result

    waiter_result, holder_result = asyncio.run(scenario())

    assert waiter_result.ok is False
    assert waiter_result.reason == "database_timeout"
    assert holder_result == DatabaseReadinessResult(ok=True, reason=None)
    assert calls == 1


def test_d5_7_concurrency_setting_default_and_bounds() -> None:
    field = Settings.model_fields["db_readiness_max_concurrent_requests"]

    assert field.default == 4
    assert field.annotation is int
    assert _settings().db_readiness_max_concurrent_requests == 4
    at_one = _settings(db_readiness_max_concurrent_requests=1)
    at_eight = _settings(db_readiness_max_concurrent_requests=8)
    assert at_one.db_readiness_max_concurrent_requests == 1
    assert at_eight.db_readiness_max_concurrent_requests == 8
    for value in (0, 9):
        with pytest.raises(ValidationError):
            _settings(db_readiness_max_concurrent_requests=value)


@pytest.mark.parametrize(
    "reject",
    [pytest.param(False, id="success"), pytest.param(True, id="permission-rejected")],
)
def test_d5_7_heartbeat_fd_cleanup_success_and_reject(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reject: bool,
) -> None:
    settings, heartbeat, now = _write_heartbeat(tmp_path, monkeypatch)
    if reject:
        os.chmod(heartbeat, 0o644)
    real_os = health_probes.os
    opened: list[int] = []
    closed: list[int] = []
    monkeypatch.setattr(health_probes, "os", _OsProxy(real_os, opened, closed))

    result = health_probes.read_worker_heartbeat(settings, now=now)

    if reject:
        assert result.state == "corrupt"
        assert result.reason == "worker_permissions_invalid"
    else:
        assert result.state == "healthy"
        assert result.ok is True
    assert opened
    assert sorted(opened) == sorted(closed)


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        pytest.param("corrupt", "worker_corrupt", id="corrupt"),
        pytest.param("stale", "worker_stale", id="stale"),
        pytest.param("stopped", "worker_stopped", id="stopped"),
        pytest.param(
            "identity_mismatch",
            "worker_identity_mismatch",
            id="identity-mismatch",
        ),
    ],
)
def test_d5_7_ready_worker_error_state_http(
    monkeypatch: pytest.MonkeyPatch,
    state: str,
    reason: str,
) -> None:
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)

    def fake_read_worker_heartbeat(
        settings: Settings,
        *,
        now: datetime | None = None,
    ) -> WorkerReadinessResult:
        return WorkerReadinessResult(state=state, ok=False, reason=reason)

    monkeypatch.setattr(
        health_routes, "read_worker_heartbeat", fake_read_worker_heartbeat
    )
    settings = _settings(worker_required=True)
    with TestClient(create_app(settings)) as client:
        response = client.get(f"{API}/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    worker = body["checks"]["worker"]
    assert worker["state"] == state
    assert worker["reason"] == reason
    assert worker["required"] is True
    assert worker["evaluated"] is True
    assert worker["ok"] is False


def test_d5_7_ready_worker_reader_exception_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)

    def explode_read_worker_heartbeat(
        settings: Settings,
        *,
        now: datetime | None = None,
    ) -> WorkerReadinessResult:
        raise RuntimeError("secret-reader-marker")

    monkeypatch.setattr(
        health_routes, "read_worker_heartbeat", explode_read_worker_heartbeat
    )
    settings = _settings(worker_required=True)
    with TestClient(create_app(settings)) as client:
        response = client.get(f"{API}/health/ready")

    assert response.status_code == 503
    assert response.status_code != 500
    body = response.json()
    worker = body["checks"]["worker"]
    assert worker["state"] == "corrupt"
    assert worker["reason"] == "worker_corrupt"
    assert "secret-reader-marker" not in response.text


def test_d5_7_legacy_health_db_failure_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenSession:
        def execute(self, *args: object, **kwargs: object) -> object:
            raise SQLAlchemyError("secret-db-marker")

    def broken_db() -> BrokenSession:
        return BrokenSession()

    app = create_app(_settings())
    app.dependency_overrides[get_db] = broken_db
    with TestClient(app) as client:
        response = client.get(f"{API}/health")

    assert response.status_code == 503
    assert response.status_code != 500
    assert response.json() == {"detail": "数据库不可用"}
    assert "secret-db-marker" not in response.text


# CPython 3.13.18 test-environment note: these tests inspect private
# Semaphore attributes (_loop, _waiters, _value) to observe wait-state.
# Those attributes are implementation details, not cross-version APIs.


def test_d5_7_semaphore_loop_cache_isolation() -> None:
    loop_a = asyncio.new_event_loop()
    loop_b = asyncio.new_event_loop()
    try:

        async def take(limit: int) -> asyncio.Semaphore:
            first = health_probes._readiness_semaphore(limit)
            second = health_probes._readiness_semaphore(limit)
            assert first is second
            return first

        sem_a = loop_a.run_until_complete(take(1))
        sem_a_again = loop_a.run_until_complete(take(1))
        sem_b = loop_b.run_until_complete(take(2))
    finally:
        loop_a.close()
        loop_b.close()
    assert sem_a is sem_a_again
    assert sem_a is not sem_b
    assert id(loop_a) != id(loop_b)
    assert health_probes._readiness_semaphores[id(loop_a)].limit == 1
    assert health_probes._readiness_semaphores[id(loop_b)].limit == 2


def test_d5_7_semaphore_cache_released_after_loop_close() -> None:
    loop_refs: list[object] = []
    sem_refs: list[object] = []
    old_ids: list[int] = []

    async def contend() -> None:
        loop = asyncio.get_running_loop()
        sem = health_probes._readiness_semaphore(1)
        await sem.acquire()
        waiter = asyncio.create_task(sem.acquire())
        await _yield_until(
            lambda: sem._waiters is not None and len(sem._waiters) == 1
        )
        loop_refs.append(ref(loop))
        sem_refs.append(ref(sem))
        old_ids.append(id(loop))
        waiter.cancel()
        try:
            await waiter
        except asyncio.CancelledError:
            pass
        sem.release()

    asyncio.run(contend())
    gc.collect()
    assert loop_refs[0]() is None
    assert sem_refs[0]() is None
    old_slot = health_probes._readiness_semaphores[old_ids[0]]
    assert old_slot.loop_ref() is None
    assert len(health_probes._readiness_semaphores) == 1

    async def next_loop() -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        sem = health_probes._readiness_semaphore(2)
        assert len(health_probes._readiness_semaphores) == 1
        slot = next(iter(health_probes._readiness_semaphores.values()))
        assert slot is not old_slot
        assert slot.loop_ref() is loop
        assert slot.limit == 2
        return sem

    asyncio.run(next_loop())


def test_d5_7_semaphore_limit_conflict_keeps_original() -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        original = health_probes._readiness_semaphore(1)
        slot = health_probes._readiness_semaphores[id(loop)]
        await original.acquire()
        with pytest.raises(health_probes.ReadinessLimitMismatchError):
            health_probes._readiness_semaphore(2)
        assert health_probes._readiness_semaphores[id(loop)] is slot
        assert slot.limit == 1
        assert slot.semaphore_ref() is original
        original.release()
        assert not original.locked()

    asyncio.run(scenario())


def test_d5_7_semaphore_conflict_preserves_inflight_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = asyncio.Event()
    first_conn = _FakeConnection(query_gate=gate)
    next_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn, next_conn)
    first_settings = _settings(db_readiness_max_concurrent_requests=1)
    conflict_settings = _settings(db_readiness_max_concurrent_requests=2)

    async def scenario() -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        original = health_probes._readiness_semaphore(1)
        slot_before = health_probes._readiness_semaphores[id(loop)]
        first_task = asyncio.create_task(
            health_probes.check_database_readiness(first_settings)
        )
        await asyncio.wait_for(first_conn.query_started.wait(), 1.0)
        conflict = await asyncio.wait_for(
            health_probes.check_database_readiness(conflict_settings), 1.0
        )
        assert conflict == DatabaseReadinessResult(
            ok=False, reason="database_unavailable"
        )
        assert connect.await_count == 1
        assert health_probes._readiness_semaphores[id(loop)] is slot_before
        assert health_probes._readiness_semaphore(1) is original
        gate.set()
        old_result = await asyncio.wait_for(first_task, 1.0)
        assert old_result == DatabaseReadinessResult(ok=True, reason=None)
        later = await asyncio.wait_for(
            health_probes.check_database_readiness(first_settings), 1.0
        )
        assert later == DatabaseReadinessResult(ok=True, reason=None)
        assert connect.await_count == 2
        assert health_probes._readiness_semaphores[id(loop)] is slot_before
        assert health_probes._readiness_semaphore(1) is original
        return original

    original = asyncio.run(scenario())
    assert not original.locked()
    assert first_conn.close_completed == 1
    assert first_conn.closed is True
    assert next_conn.close_completed == 1
    assert next_conn.closed is True


_T05_TOTAL_TIMEOUT = 15.0


def _t05_remaining(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


def _t05_start_daemon(target: Callable[[], object]) -> tuple[threading.Thread, Future]:
    future: Future = Future()

    def runner() -> None:
        try:
            value = target()
        except BaseException as exc:
            future.set_exception(exc)
        else:
            future.set_result(value)

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    return thread, future


def _t05_cancel_pending_tasks(loop: asyncio.AbstractEventLoop) -> None:
    for task in asyncio.all_tasks(loop):
        task.cancel()


def _t05_thread_detail(
    thread: threading.Thread,
    state: dict[str, object],
    state_lock: threading.Lock,
    *,
    cleanup_stage: str,
) -> str:
    with state_lock:
        loop_id = state.get("loop_id")
        worker_phase = state.get("phase", "unknown")
    loop_display = "not_created" if loop_id is None else loop_id
    return (
        f"thread_id={thread.ident} loop_id={loop_display} "
        f"worker_phase={worker_phase} cleanup_stage={cleanup_stage}"
    )


def _t05_close_loop(loop: asyncio.AbstractEventLoop, deadline: float) -> None:
    try:
        if not loop.is_closed():
            pending = [task for task in asyncio.all_tasks(loop) if not task.done()]
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(
                    asyncio.wait_for(
                        asyncio.gather(*pending, return_exceptions=True),
                        timeout=_t05_remaining(deadline),
                    )
                )
            loop.run_until_complete(
                asyncio.wait_for(
                    loop.shutdown_asyncgens(),
                    timeout=_t05_remaining(deadline),
                )
            )
    finally:
        if not loop.is_closed():
            loop.close()
        asyncio.set_event_loop(None)


async def _t05_a_scenario(limit: int, deadline: float) -> dict[str, object]:
    loop = asyncio.get_running_loop()
    first = health_probes._readiness_semaphore(limit)
    second = health_probes._readiness_semaphore(limit)
    assert first is second
    acquired = 0
    try:
        for _ in range(limit):
            assert await asyncio.wait_for(
                first.acquire(),
                timeout=_t05_remaining(deadline),
            ) is True
            acquired += 1
        assert first.locked()
    finally:
        for _ in range(acquired):
            first.release()
    assert not first.locked()
    return {"thread_id": threading.get_ident(), "loop_id": id(loop), "sem": first}


def _t05_a_worker(
    index: int,
    limit: int,
    barrier: threading.Barrier,
    loops: dict[int, asyncio.AbstractEventLoop],
    loops_lock: threading.Lock,
    deadline: float,
    observation: dict[str, object],
) -> dict[str, object]:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    thread_id = threading.get_ident()
    record: dict[str, object] = {
        "index": index,
        "thread_id": thread_id,
        "loop_id": id(loop),
        "limit": limit,
        "error_type": None,
        "cleanup_error_type": None,
        "loop_closed": False,
    }
    with loops_lock:
        loops[thread_id] = loop
        observation["thread_id"] = thread_id
        observation["loop_id"] = id(loop)
        observation["phase"] = "barrier_wait"
    try:
        barrier.wait(timeout=_t05_remaining(deadline))
        with loops_lock:
            observation["phase"] = "scenario"
        record.update(
            loop.run_until_complete(
                asyncio.wait_for(
                    _t05_a_scenario(limit, deadline),
                    timeout=_t05_remaining(deadline),
                )
            )
        )
    except BaseException as exc:
        record["error_type"] = type(exc).__name__
        record["error_message"] = str(exc)
    finally:
        with loops_lock:
            observation["phase"] = "loop_cleanup"
        try:
            _t05_close_loop(loop, deadline)
            record["loop_closed"] = loop.is_closed()
        except BaseException as exc:
            record["cleanup_error_type"] = type(exc).__name__
            record["cleanup_error_message"] = str(exc)
        finally:
            with loops_lock:
                if record.get("cleanup_error_type") is not None:
                    observation["phase"] = "cleanup_failed"
                elif record.get("loop_closed") is True:
                    observation["phase"] = "finished"
                else:
                    observation["phase"] = "cleanup_failed"
    return record


def _t05_a_multithread() -> None:
    count = 4
    limit_by_index = (1, 2, 3, 4)
    deadline = time.monotonic() + _T05_TOTAL_TIMEOUT
    barrier = threading.Barrier(count)
    loops: dict[int, asyncio.AbstractEventLoop] = {}
    loops_lock = threading.Lock()
    observations: list[dict[str, object]] = [
        {"thread_id": None, "loop_id": None, "phase": "not_started"}
        for _ in range(count)
    ]
    threads: list[threading.Thread] = []
    futures: list[Future] = []
    for index, limit in enumerate(limit_by_index):
        thread, future = _t05_start_daemon(
            lambda index=index, limit=limit, observation=observations[index]: (
                _t05_a_worker(
                    index,
                    limit,
                    barrier,
                    loops,
                    loops_lock,
                    deadline,
                    observation,
                )
            )
        )
        threads.append(thread)
        futures.append(future)
    records: list[dict[str, object]] = []
    timed_out = False
    fatal: BaseException | None = None
    try:
        for future in futures:
            records.append(future.result(timeout=_t05_remaining(deadline)))
    except TimeoutError:
        timed_out = True
    except BaseException as exc:
        fatal = exc
    cancellation_errors: list[str] = []
    if timed_out or fatal is not None:
        barrier.abort()
        with loops_lock:
            current_loops = list(loops.items())
        for loop_thread_id, loop in current_loops:
            try:
                loop.call_soon_threadsafe(_t05_cancel_pending_tasks, loop)
            except BaseException as exc:
                cancellation_errors.append(
                    f"thread_id={loop_thread_id} loop_id={id(loop)} "
                    f"cancel dispatch failed: {type(exc).__name__}: {exc}"
                )
    for thread in threads:
        thread.join(timeout=_t05_remaining(deadline))
    with loops_lock:
        observations_snapshot = [dict(observation) for observation in observations]
    alive_details = [
        _t05_thread_detail(
            thread,
            observations_snapshot[index],
            loops_lock,
            cleanup_stage="T05-A future/join cleanup",
        )
        for index, thread in enumerate(threads)
        if thread.is_alive()
    ]
    errors = [
        record
        for record in records
        if record.get("error_type") is not None
        or record.get("cleanup_error_type") is not None
        or record.get("loop_closed") is not True
    ]
    failures: list[str] = []
    if fatal is not None:
        failures.append(f"fatal {type(fatal).__name__}: {fatal}")
    if timed_out:
        failures.append(
            f"deadline exhausted waiting for futures; records={len(records)}"
        )
    if alive_details:
        failures.append(
            "threads alive after deadline: " + "; ".join(alive_details)
        )
    if cancellation_errors:
        failures.append("; ".join(cancellation_errors))
    if errors:
        failures.append(f"worker/cleanup errors: {errors}")
    if failures:
        message = "T05-A bounded cleanup failed: " + " | ".join(failures)
        if fatal is not None:
            raise AssertionError(message) from fatal
        raise AssertionError(message)
    assert len(records) == count
    assert len({record["thread_id"] for record in records}) == count
    assert len({record["loop_id"] for record in records}) == count
    assert len({id(record["sem"]) for record in records}) == count
    assert sorted(record["limit"] for record in records) == list(limit_by_index)
    assert all(record.get("loop_closed") is True for record in records)


def _t05_b_cross_loop_probe() -> None:
    ready = threading.Event()
    release = threading.Event()
    state: dict[str, object] = {
        "thread_id": None,
        "loop_id": None,
        "phase": "not_started",
    }
    state_lock = threading.Lock()
    release_signal: dict[str, object] = {"loop": None, "event": None}
    deadline = time.monotonic() + _T05_TOTAL_TIMEOUT

    def a_target() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        with state_lock:
            state["thread_id"] = threading.get_ident()
            state["loop_id"] = id(loop)
            state["phase"] = "owner_setup"
        try:

            async def owner() -> int:
                loop_now = asyncio.get_running_loop()
                sem_a = health_probes._readiness_semaphore(1)
                await asyncio.wait_for(
                    sem_a.acquire(),
                    timeout=_t05_remaining(deadline),
                )
                waiter = asyncio.create_task(sem_a.acquire())
                await asyncio.wait_for(
                    _yield_until(
                        lambda: sem_a._waiters is not None
                        and len(sem_a._waiters) == 1
                    ),
                    timeout=_t05_remaining(deadline),
                )
                with state_lock:
                    state["sem_a"] = sem_a
                    state["bound_to_a"] = sem_a._loop is loop_now
                    state["waiters_at_probe"] = len(sem_a._waiters or ())
                    state["phase"] = "waiting_for_release"
                    release_event = asyncio.Event()
                    release_signal["loop"] = loop_now
                    release_signal["event"] = release_event
                    release_already_set = release.is_set()
                if release_already_set:
                    release_event.set()
                ready.set()
                await asyncio.wait_for(
                    release_event.wait(),
                    timeout=_t05_remaining(deadline),
                )
                sem_a.release()
                with state_lock:
                    state["phase"] = "releasing_waiter"
                await asyncio.wait_for(
                    waiter,
                    timeout=_t05_remaining(deadline),
                )
                sem_a.release()
                return sem_a._value

            with state_lock:
                state["phase"] = "owner_scenario"
            value_after = loop.run_until_complete(
                asyncio.wait_for(owner(), timeout=_t05_remaining(deadline))
            )
            with state_lock:
                state["value_after"] = value_after
        except BaseException as exc:
            with state_lock:
                state["error_type"] = type(exc).__name__
                state["error_message"] = str(exc)
        finally:
            with state_lock:
                state["phase"] = "loop_cleanup"
            try:
                _t05_close_loop(loop, deadline)
                with state_lock:
                    state["loop_closed"] = loop.is_closed()
            except BaseException as exc:
                with state_lock:
                    state["cleanup_error_type"] = type(exc).__name__
                    state["cleanup_error_message"] = str(exc)
                    state["loop_closed"] = loop.is_closed()
            finally:
                with state_lock:
                    if state.get("cleanup_error_type") is not None:
                        state["phase"] = "cleanup_failed"
                    elif state.get("loop_closed") is True:
                        state["phase"] = "finished"
                    else:
                        state["phase"] = "cleanup_failed"
                ready.set()

    thread, future = _t05_start_daemon(a_target)
    loop_b: asyncio.AbstractEventLoop | None = None
    outcome: str | None = None
    setup_failure: str | None = None
    primary_error: BaseException | None = None
    cleanup_errors: list[str] = []
    try:
        if not ready.wait(timeout=_t05_remaining(deadline)):
            setup_failure = "T05-B loop A did not reach its ready state"
        with state_lock:
            state_snapshot = dict(state)
        if setup_failure is None:
            if state_snapshot.get("error_type") is not None:
                setup_failure = f"T05-B loop A setup error: {state_snapshot}"
            else:
                assert state_snapshot.get("bound_to_a") is True
                assert state_snapshot.get("waiters_at_probe") == 1
                sem_a = state_snapshot["sem_a"]
                loop_b = asyncio.new_event_loop()
                asyncio.set_event_loop(loop_b)

                async def b_probe() -> tuple[str, str | None, str | None]:
                    sem_b = health_probes._readiness_semaphore(1)
                    assert sem_b is not sem_a
                    assert sem_b is health_probes._readiness_semaphore(1)
                    try:
                        await asyncio.wait_for(
                            sem_a.acquire(),
                            timeout=_t05_remaining(deadline),
                        )
                    except RuntimeError as exc:
                        return "runtime_error", type(exc).__name__, str(exc)
                    except TimeoutError:
                        return "timeout", None, None
                    else:
                        return "no_exception", None, None

                outcome, detail_type, detail = loop_b.run_until_complete(
                    asyncio.wait_for(b_probe(), timeout=_t05_remaining(deadline))
                )
                # Hard guarantee: helper isolation was asserted above. The
                # direct misuse outcome below is an observation of CPython,
                # not a language guarantee and not a required RuntimeError
                # in every implementation.
                if outcome == "runtime_error":
                    assert detail_type == "RuntimeError"
                    assert "different event loop" in (detail or "")
                elif outcome not in {"timeout", "no_exception"}:
                    setup_failure = (
                        f"T05-B unexpected cross-loop outcome: {outcome}"
                    )
    except BaseException as exc:
        primary_error = exc
    finally:
        release.set()
        with state_lock:
            release_loop = release_signal["loop"]
            release_event = release_signal["event"]
        if isinstance(release_loop, asyncio.AbstractEventLoop) and isinstance(
            release_event, asyncio.Event
        ):
            if not release_loop.is_closed():
                try:
                    release_loop.call_soon_threadsafe(release_event.set)
                except BaseException as exc:
                    cleanup_errors.append(
                        "loop-A release signal: "
                        f"{type(exc).__name__}: {exc}"
                    )
        if loop_b is not None:
            try:
                _t05_close_loop(loop_b, deadline)
            except BaseException as exc:
                cleanup_errors.append(
                    f"loop-B cleanup: {type(exc).__name__}: {exc}"
                )
        try:
            future.result(timeout=_t05_remaining(deadline))
        except TimeoutError:
            with state_lock:
                state["a_future_timeout"] = True
        except BaseException as exc:
            with state_lock:
                state["a_future_error_type"] = type(exc).__name__
                state["a_future_error_message"] = str(exc)
        thread.join(timeout=_t05_remaining(deadline))
        with state_lock:
            state["thread_alive_after_join"] = thread.is_alive()
            final_state = dict(state)

    failures: list[str] = []
    if primary_error is not None:
        failures.append(
            f"primary error {type(primary_error).__name__}: {primary_error}"
        )
    if setup_failure is not None:
        failures.append(setup_failure)
    if final_state.get("error_type") is not None:
        failures.append(f"T05-B loop A error: {final_state}")
    if cleanup_errors:
        failures.append("; ".join(cleanup_errors))
    if final_state.get("cleanup_error_type") is not None:
        failures.append(f"T05-B loop A cleanup error: {final_state}")
    if final_state.get("a_future_timeout") is True:
        failures.append("T05-B loop A future did not finish within deadline")
    if final_state.get("a_future_error_type") is not None:
        failures.append(
            "T05-B loop A future error: "
            f"{final_state.get('a_future_error_type')}: "
            f"{final_state.get('a_future_error_message')}"
        )
    if thread.is_alive():
        failures.append(
            "thread alive after deadline: "
            + _t05_thread_detail(
                thread,
                final_state,
                state_lock,
                cleanup_stage="T05-B future/join cleanup",
            )
        )
    if final_state.get("loop_closed") is not True:
        failures.append("T05-B loop A was not closed")
    if outcome is not None and outcome not in {
        "runtime_error",
        "timeout",
        "no_exception",
    }:
        failures.append(f"T05-B unexpected cross-loop outcome: {outcome}")
    if outcome == "runtime_error" and final_state.get("value_after") != 1:
        failures.append(
            f"T05-B loop A value_after={final_state.get('value_after')}"
        )
    if failures:
        message = "T05-B bounded cleanup failed: " + " | ".join(failures)
        if primary_error is not None:
            raise AssertionError(message) from primary_error
        raise AssertionError(message)


def test_d5_7_semaphore_cache_multithread_stress() -> None:
    _t05_a_multithread()
    _t05_b_cross_loop_probe()


def test_d5_7_ready_limit_conflict_is_controlled_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_conn = _FakeConnection()
    connect = _install_connect(monkeypatch, first_conn)
    settings = _settings(
        worker_required=False,
        db_readiness_max_concurrent_requests=1,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        initial = client.get(f"{API}/health/ready")
        assert initial.status_code == 200
        app.state.settings = settings.model_copy(
            update={"db_readiness_max_concurrent_requests": 2}
        )
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    assert response.status_code != 500
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"] == {
        "ok": False,
        "reason": "database_unavailable",
    }
    assert connect.await_count == 1
    assert "ReadinessLimitMismatchError" not in response.text
    assert "Traceback" not in response.text
    assert "db_readiness_max_concurrent_requests" not in response.text
    assert "postgresql" not in response.text


@pytest.mark.parametrize(
    ("probe_error", "expected_reason"),
    [
        pytest.param(TimeoutError("query timeout"), "database_timeout", id="timeout"),
        pytest.param(
            psycopg.errors.OperationalError("database down"),
            "database_unavailable",
            id="unavailable",
        ),
    ],
)
def test_d5_7_ready_timeout_unavailable_still_503(
    monkeypatch: pytest.MonkeyPatch,
    probe_error: Exception,
    expected_reason: str,
) -> None:
    conn = _FakeConnection(execute_error=probe_error)
    _install_connect(monkeypatch, conn)
    settings = _settings(worker_required=False)
    with TestClient(create_app(settings)) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    assert response.status_code != 500
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"] == {
        "ok": False,
        "reason": expected_reason,
    }


def test_d5_7_semaphore_cache_same_loop_concurrent_init(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[asyncio.Semaphore] = []
    original_semaphore = asyncio.Semaphore

    def counting_semaphore(limit: int) -> asyncio.Semaphore:
        semaphore = original_semaphore(limit)
        created.append(semaphore)
        return semaphore

    monkeypatch.setattr(health_probes.asyncio, "Semaphore", counting_semaphore)
    gate = asyncio.Event()

    async def scenario() -> None:
        active = 0
        max_active = 0
        semaphores: list[asyncio.Semaphore] = []

        async def request() -> None:
            nonlocal active, max_active
            semaphore = health_probes._readiness_semaphore(2)
            semaphores.append(semaphore)
            async with semaphore:
                active += 1
                max_active = max(max_active, active)
                await gate.wait()
                active -= 1

        tasks = [asyncio.create_task(request()) for _ in range(6)]
        await _yield_until(lambda: active == 2)
        for _ in range(5):
            await asyncio.sleep(0)
        assert active == 2
        assert max_active == 2
        assert len(created) == 1
        assert all(semaphore is created[0] for semaphore in semaphores)
        assert len(created[0]._waiters or ()) == 4
        gate.set()
        await asyncio.gather(*tasks)
        assert active == 0
        assert not created[0].locked()

    asyncio.run(scenario())
    assert len(created) == 1
