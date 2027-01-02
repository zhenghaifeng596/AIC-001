from __future__ import annotations

import asyncio
import json
import os
import stat
import threading
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from ai_company import __version__
from ai_company.api.routes import health as health_routes
from ai_company.config import Settings
from ai_company.main import create_app
from ai_company.schemas.logs import HealthResponse
from ai_company.services import health_probes
from ai_company.services.health_probes import DatabaseReadinessResult

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
WORKER_ID = "a5-test-worker"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要D5-7另行授权的aic001_a5_test环境",
    ),
]


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": TEST_DATABASE_URL or "postgresql://a5:test@127.0.0.1:1/aic001_a5_test",
        "jwt_secret": "a5-health-test-secret-" + "x" * 40,
        "worker_required": False,
        "worker_expected_id": WORKER_ID,
    }
    values.update(overrides)
    return Settings(**values)


def _payload(
    now: datetime,
    *,
    state: str = "running",
    worker_id: str = WORKER_ID,
    last_seen: datetime | None = None,
    started: datetime | None = None,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "state": state,
        "pid": 4242,
        "worker_id": worker_id,
        "instance_id": str(uuid4()),
        "started_at": (started or (now - timedelta(seconds=10))).isoformat(),
        "last_seen_at": (last_seen or (now - timedelta(seconds=1))).isoformat(),
    }


def _write_heartbeat(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, object],
) -> tuple[Settings, Path]:
    root = tmp_path / "trusted-root"
    runtime = root / "runtime"
    a5 = runtime / "a5"
    a5.mkdir(parents=True)
    os.chmod(runtime, 0o700)
    os.chmod(a5, 0o700)
    heartbeat = a5 / "worker_heartbeat.json"
    heartbeat.write_text(json.dumps(payload), encoding="utf-8")
    os.chmod(heartbeat, 0o600)
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", root)
    settings = _settings(worker_required=True)
    return settings, heartbeat


async def _db_ok(_: Settings) -> DatabaseReadinessResult:
    return DatabaseReadinessResult(ok=True, reason=None)


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_a5_legacy_health_unchanged() -> None:
    assert set(HealthResponse.model_fields) == {
        "status",
        "service",
        "version",
        "environment",
        "database",
    }
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()
    settings = _settings(app_env="test")
    with _client(settings) as client:
        response = client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
        "environment": "test",
        "database": "ok",
    }


def test_a5_live_does_not_call_database_or_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def must_not_probe(_: Settings) -> DatabaseReadinessResult:
        raise AssertionError("live must not probe the database")

    def must_not_read(_: Settings) -> health_probes.WorkerReadinessResult:
        raise AssertionError("live must not read the worker heartbeat")

    monkeypatch.setattr(health_routes, "check_database_readiness", must_not_probe)
    monkeypatch.setattr(health_routes, "read_worker_heartbeat", must_not_read)
    with _client(_settings()) as client:
        response = client.get(f"{API}/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"
    assert "database" not in response.json()
    assert "worker" not in response.json()


def test_a5_ready_worker_not_required_db_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)
    with _client(_settings(worker_required=False)) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["worker_required"] is False
    assert body["checks"]["database"] == {"ok": True, "reason": None}
    assert body["checks"]["worker"]["required"] is False
    assert body["checks"]["worker"]["evaluated"] is False
    assert body["checks"]["worker"]["ok"] is None
    assert body["checks"]["worker"]["state"] == "not_required"


def test_a5_ready_200_db_ok_worker_fresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(UTC)
    settings, heartbeat = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    assert stat.S_IMODE(heartbeat.stat().st_mode) == 0o600
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)
    with _client(settings) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["worker_required"] is True
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["worker"]["state"] == "healthy"
    assert body["checks"]["worker"]["evaluated"] is True
    assert body["checks"]["worker"]["ok"] is True
    assert body["checks"]["worker"]["reason"] is None
    assert datetime.fromisoformat(body["checks"]["worker"]["last_seen_at"]).utcoffset() == (
        timedelta(0)
    )
    assert datetime.fromisoformat(body["checked_at"]).utcoffset() == timedelta(0)


def test_a5_ready_503_worker_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)
    with _client(_settings(worker_required=True)) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["ok"] is True
    assert body["checks"]["worker"]["ok"] is False
    assert body["checks"]["worker"]["evaluated"] is True
    assert body["checks"]["worker"]["state"] == "missing"
    assert body["checks"]["worker"]["reason"] == "worker_missing"


def test_a5_ready_503_database_unavailable_distinct(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def db_unavailable(_: Settings) -> DatabaseReadinessResult:
        return DatabaseReadinessResult(ok=False, reason="database_unavailable")

    monkeypatch.setattr(health_routes, "check_database_readiness", db_unavailable)
    with _client(_settings(worker_required=True)) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["checks"]["database"] == {
        "ok": False,
        "reason": "database_unavailable",
    }
    assert body["checks"]["worker"]["evaluated"] is False
    assert body["checks"]["worker"]["ok"] is False
    assert body["checks"]["worker"]["state"] == "unknown"
    assert body["checks"]["worker"]["reason"] == "database_unavailable"
    assert "127.0.0.1" not in response.text
    assert "postgresql" not in response.text


def test_a5_ready_db_timeout_returns_503_database_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def db_timeout(_: Settings) -> DatabaseReadinessResult:
        return DatabaseReadinessResult(ok=False, reason="database_timeout")

    monkeypatch.setattr(health_routes, "check_database_readiness", db_timeout)
    with _client(_settings()) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == {
        "ok": False,
        "reason": "database_timeout",
    }


def test_a5_ready_worker_unconfigured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(health_routes, "check_database_readiness", _db_ok)
    with _client(_settings(worker_required=True, worker_expected_id=None)) as client:
        response = client.get(f"{API}/health/ready")
    assert response.status_code == 503
    worker = response.json()["checks"]["worker"]
    assert worker["state"] == "unknown"
    assert worker["reason"] == "worker_unconfigured"


def test_a5_heartbeat_fresh_and_owner_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    settings, _ = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "healthy"
    assert result.ok is True
    assert result.age_seconds == 1.0

    real_euid = os.geteuid()
    monkeypatch.setattr(health_probes.os, "geteuid", lambda: real_euid + 1)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "identity_mismatch"
    assert result.reason == "worker_owner_mismatch"


def test_a5_heartbeat_directory_and_file_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    settings, heartbeat = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    runtime = heartbeat.parent.parent
    os.chmod(runtime, 0o755)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "corrupt"
    assert result.reason == "worker_permissions_invalid"
    os.chmod(runtime, 0o700)
    os.chmod(heartbeat, 0o644)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "corrupt"
    assert result.reason == "worker_permissions_invalid"


def test_a5_heartbeat_rejects_parent_and_file_symlinks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    root = tmp_path / "project"
    root.mkdir()
    outside_runtime = tmp_path / "outside-runtime"
    outside_runtime.mkdir()
    os.chmod(outside_runtime, 0o700)
    os.symlink(outside_runtime, root / "runtime")
    a5 = outside_runtime / "a5"
    a5.mkdir()
    os.chmod(a5, 0o700)
    heartbeat = a5 / "worker_heartbeat.json"
    heartbeat.write_text(json.dumps(_payload(now)), encoding="utf-8")
    os.chmod(heartbeat, 0o600)
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", root)
    settings = _settings(worker_required=True)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.reason == "worker_path_unsafe"

    # Use an ordinary parent path but make the final filename a symlink.
    root2 = tmp_path / "project2"
    a5b = root2 / "runtime" / "a5"
    a5b.mkdir(parents=True)
    os.chmod(root2 / "runtime", 0o700)
    os.chmod(a5b, 0o700)
    real_file = tmp_path / "real-heartbeat.json"
    real_file.write_text(json.dumps(_payload(now)), encoding="utf-8")
    os.chmod(real_file, 0o600)
    os.symlink(real_file, a5b / "worker_heartbeat.json")
    monkeypatch.setattr(health_probes, "PROJECT_ROOT", root2)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.reason == "worker_path_unsafe"


def test_a5_heartbeat_regular_size_and_nlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    settings, heartbeat = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    os.link(heartbeat, heartbeat.with_name("extra-link"))
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "corrupt"
    assert result.reason == "worker_corrupt"

    heartbeat.unlink()
    heartbeat.write_bytes(b"x" * 4097)
    os.chmod(heartbeat, 0o600)
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.reason == "worker_too_large"


def test_a5_heartbeat_timezone_utc_and_future_skew(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    offset = timezone(timedelta(hours=8))
    settings, heartbeat = _write_heartbeat(
        tmp_path,
        monkeypatch,
        _payload(now, last_seen=(now - timedelta(seconds=1)).astimezone(offset)),
    )
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "healthy"
    assert result.last_seen_at == now - timedelta(seconds=1)
    assert result.last_seen_at.utcoffset() == timedelta(0)

    heartbeat.write_text(
        json.dumps(_payload(now, last_seen=now + timedelta(seconds=5))),
        encoding="utf-8",
    )
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "healthy"
    heartbeat.write_text(
        json.dumps(_payload(now, last_seen=now + timedelta(seconds=5, milliseconds=1))),
        encoding="utf-8",
    )
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "corrupt"
    assert result.reason == "worker_time_invalid"


def test_a5_heartbeat_stale_stopped_identity_and_naive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    settings, heartbeat = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    heartbeat.write_text(
        json.dumps(
            _payload(
                now,
                started=now - timedelta(seconds=100),
                last_seen=now - timedelta(seconds=45),
            )
        ),
        encoding="utf-8",
    )
    assert health_probes.read_worker_heartbeat(settings, now=now).state == "healthy"
    heartbeat.write_text(
        json.dumps(
            _payload(
                now,
                started=now - timedelta(seconds=100),
                last_seen=now - timedelta(seconds=45, milliseconds=1),
            )
        ),
        encoding="utf-8",
    )
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "stale"
    assert result.reason == "worker_stale"
    heartbeat.write_text(json.dumps(_payload(now, state="stopped")), encoding="utf-8")
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "stopped"
    assert result.reason == "worker_stopped"
    heartbeat.write_text(json.dumps(_payload(now, worker_id="other-worker")), encoding="utf-8")
    result = health_probes.read_worker_heartbeat(settings, now=now)
    assert result.state == "identity_mismatch"
    naive = now.replace(tzinfo=None)
    heartbeat.write_text(json.dumps(_payload(now, last_seen=naive)), encoding="utf-8")
    assert health_probes.read_worker_heartbeat(settings, now=now).reason == "worker_time_invalid"


def test_a5_database_timeout_classification_without_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _settings()

    async def connect_timeout(*args: object, **kwargs: object) -> object:
        raise psycopg.errors.ConnectionTimeout("connection timeout expired")

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", connect_timeout)
    result = asyncio.run(health_probes.check_database_readiness(settings))
    assert result.ok is False
    assert result.reason == "database_timeout"

    async def slow_connect(*args: object, **kwargs: object) -> object:
        await asyncio.sleep(1)
        return None

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", slow_connect)
    short_settings = settings.model_copy(update={"db_readiness_total_timeout_seconds": 0.01})
    result = asyncio.run(health_probes.check_database_readiness(short_settings))
    assert result.ok is False
    assert result.reason == "database_timeout"


def test_a5_heartbeat_fifo_is_rejected_without_blocking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    settings, heartbeat = _write_heartbeat(tmp_path, monkeypatch, _payload(now))
    heartbeat.unlink()
    os.mkfifo(heartbeat)
    os.chmod(heartbeat, 0o600)
    result: dict[str, health_probes.WorkerReadinessResult] = {}

    def read() -> None:
        result["result"] = health_probes.read_worker_heartbeat(settings, now=now)

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    thread.join(timeout=2.0)
    assert not thread.is_alive(), "FIFO heartbeat must not block readiness"
    assert result["result"].state == "corrupt"
    assert result["result"].reason == "worker_corrupt"
