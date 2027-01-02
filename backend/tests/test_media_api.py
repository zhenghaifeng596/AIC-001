from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.enums import TaskStatus
from ai_company.db.models import (
    MediaApproval,
    MediaProject,
    MediaVersion,
    MediaWorkflowRun,
    Task,
    TaskLog,
)
from ai_company.main import create_app

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

FOUNDER = {
    "email": "media-founder@example.com",
    "display_name": "媒体 API 测试创始人",
    "password": "MediaFounderPass123!",
}
MEMBER = {
    "email": "media-member@example.com",
    "display_name": "媒体 API 测试成员",
    "password": "MediaMemberPass123!",
}
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="media-api-test-jwt-secret-" + "m" * 40,
        access_token_expire_minutes=60,
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
    )


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def client(api_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(api_settings)) as test_client:
        yield test_client


def _truncate_all(engine: Engine) -> None:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    _truncate_all(api_engine)
    try:
        yield
    finally:
        _truncate_all(api_engine)


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _bootstrap(client: TestClient) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    return response.json(), _login(client, FOUNDER["email"], FOUNDER["password"])


def _create_member(
    client: TestClient, admin_headers: dict[str, str]
) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(
        f"{API}/users",
        headers=admin_headers,
        json=MEMBER,
    )
    assert response.status_code == 201, response.text
    return response.json(), _login(client, MEMBER["email"], MEMBER["password"])


def _project_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": "V3 媒体 API 测试项目",
        "brief": "用于验证媒体项目/版本/工作流任务管理 API。",
        "target_platforms": ["mock_platform"],
        "deadline_at": "2026-12-31T10:00:00+08:00",
        "manifest": {"schema_version": 1, "copy": "初稿"},
    }
    payload.update(overrides)
    return payload


def _create_project(
    client: TestClient, headers: dict[str, str], **overrides: object
) -> dict[str, object]:
    response = client.post(
        f"{API}/media/projects", headers=headers, json=_project_payload(**overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_run(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    *,
    workflow_code: str = "WF-MEDIA-05",
    key: str = "media-api-run-1",
    version_id: str | None = None,
    max_retries: int = 1,
) -> dict[str, object]:
    body: dict[str, object] = {
        "workflow_code": workflow_code,
        "project_id": project_id,
        "idempotency_key": key,
        "max_retries": max_retries,
        "timeout_at": "2026-12-31T10:00:00+08:00",
    }
    if version_id is not None:
        body["version_id"] = version_id
    response = client.post(f"{API}/media/workflow-runs", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _canonical_sha(manifest: dict[str, object]) -> str:
    data = json.dumps(
        manifest,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _db_task(api_engine: Engine, task_id: str) -> Task:
    with Session(api_engine) as db:
        task = db.get(Task, UUID(task_id))
        assert task is not None
        return task


def test_create_project_list_and_access_control(client: TestClient, api_engine: Engine) -> None:
    founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_member(client, founder_headers)

    assert client.get(f"{API}/media/projects").status_code == 401

    project = _create_project(client, founder_headers)
    assert re.fullmatch(r"MEDIA-[0-9]{8}-[0-9]{4}", str(project["project_number"]))
    assert project["owner_id"] == founder["id"]
    assert project["created_by_id"] == founder["id"]
    version = project["current_version"]
    assert isinstance(version, dict)
    assert version["version_no"] == 1
    assert version["status"] == "draft"
    assert version["is_current"] is True
    assert version["parent_version_id"] is None
    assert re.fullmatch(r"[0-9a-f]{64}", str(version["manifest_sha256"]))
    assert version["manifest"] == _project_payload()["manifest"]

    detail = client.get(f"{API}/media/projects/{project['id']}", headers=founder_headers)
    assert detail.status_code == 200
    assert detail.json()["current_version"]["id"] == version["id"]

    versions = client.get(f"{API}/media/projects/{project['id']}/versions", headers=founder_headers)
    assert versions.status_code == 200
    assert versions.json()["total"] == 1
    assert versions.json()["items"][0]["id"] == version["id"]

    # A non-owner member cannot read or mutate the founder's media project.
    assert (
        client.get(f"{API}/media/projects/{project['id']}", headers=member_headers).status_code
        == 403
    )
    assert (
        client.get(f"{API}/media/versions/{version['id']}", headers=member_headers).status_code
        == 403
    )
    assert (
        client.post(
            f"{API}/media/projects/{project['id']}/versions",
            headers=member_headers,
            json={"manifest": {"schema_version": 1}},
        ).status_code
        == 403
    )
    assert client.get(f"{API}/media/projects", headers=member_headers).json()["total"] == 0

    member_project = _create_project(client, member_headers, title="成员自己的媒体项目")
    assert member_project["project_number"] != project["project_number"]
    assert client.get(f"{API}/media/projects", headers=member_headers).json()["total"] == 1
    assert client.get(f"{API}/media/projects", headers=founder_headers).json()["total"] == 2
    assert (
        client.get(
            f"{API}/media/projects/{member_project['id']}", headers=founder_headers
        ).status_code
        == 200
    )

    # No database rows were required to have active approvals while checking access.
    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaProject)) == 2
        assert db.scalar(select(func.count()).select_from(MediaVersion)) == 2


def test_new_version_revokes_old_approvals_and_keeps_history(
    client: TestClient, api_engine: Engine
) -> None:
    founder, headers = _bootstrap(client)
    project = _create_project(client, headers)
    old_version = project["current_version"]
    assert isinstance(old_version, dict)
    founder_id = UUID(str(founder["id"]))
    old_version_id = UUID(str(old_version["id"]))
    project_id = UUID(str(project["id"]))
    manifest_hash = str(old_version["manifest_sha256"])

    with Session(api_engine) as db:
        now = datetime.now(UTC)
        db.add_all(
            [
                MediaApproval(
                    project_id=project_id,
                    version_id=old_version_id,
                    manifest_sha256=manifest_hash,
                    status="pending",
                    requested_by_id=founder_id,
                ),
                MediaApproval(
                    project_id=project_id,
                    version_id=old_version_id,
                    manifest_sha256=manifest_hash,
                    status="approved",
                    requested_by_id=founder_id,
                    approver_id=founder_id,
                    decided_at=now,
                ),
            ]
        )
        db.commit()

    response = client.post(
        f"{API}/media/projects/{project_id}/versions",
        headers=headers,
        json={"manifest": {"schema_version": 1, "copy": "第二版"}},
    )
    assert response.status_code == 201, response.text
    new_version = response.json()
    assert new_version["version_no"] == 2
    assert new_version["status"] == "draft"
    assert new_version["is_current"] is True
    assert new_version["parent_version_id"] == old_version["id"]
    assert new_version["manifest_sha256"] == _canonical_sha({"schema_version": 1, "copy": "第二版"})

    with Session(api_engine) as db:
        old = db.get(MediaVersion, old_version_id)
        assert old is not None and old.is_current is False
        approvals = db.scalars(
            select(MediaApproval).where(MediaApproval.version_id == old_version_id)
        ).all()
        assert len(approvals) == 2
        assert {approval.status for approval in approvals} == {"revoked"}
        assert all(approval.revoked_at is not None for approval in approvals)

    versions = client.get(f"{API}/media/projects/{project['id']}/versions", headers=headers).json()
    assert versions["total"] == 2
    assert [item["version_no"] for item in versions["items"]] == [2, 1]
    old_again = client.get(f"{API}/media/versions/{old_version['id']}", headers=headers)
    assert old_again.status_code == 200
    assert old_again.json()["is_current"] is False


def test_manifest_hash_is_canonical_and_input_validation(client: TestClient) -> None:
    _, headers = _bootstrap(client)
    manifest = {"z": 1, "a": {"y": 2, "x": 3}}
    project = _create_project(client, headers, manifest=manifest)
    version = project["current_version"]
    assert isinstance(version, dict)
    assert version["manifest_sha256"] == _canonical_sha(manifest)

    reordered = client.post(
        f"{API}/media/projects/{project['id']}/versions",
        headers=headers,
        json={"manifest": {"a": {"x": 3, "y": 2}, "z": 1}},
    )
    assert reordered.status_code == 201, reordered.text
    assert reordered.json()["manifest_sha256"] == version["manifest_sha256"]

    no_timezone = client.post(
        f"{API}/media/projects",
        headers=headers,
        json=_project_payload(deadline_at="2026-12-31T10:00:00"),
    )
    assert no_timezone.status_code == 422
    missing_source = client.post(
        f"{API}/media/projects",
        headers=headers,
        json=_project_payload(source_task_id=str(uuid4())),
    )
    assert missing_source.status_code == 404
    invalid_workflow = client.post(
        f"{API}/media/workflow-runs",
        headers=headers,
        json={
            "workflow_code": "WF-MEDIA-15",
            "project_id": project["id"],
            "idempotency_key": "invalid-code-key",
        },
    )
    assert invalid_workflow.status_code == 422


def test_workflow_run_creation_is_idempotent_and_links_task(
    client: TestClient, api_engine: Engine
) -> None:
    founder, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]))
    assert run["status"] == "queued"
    assert run["workflow_version"] == 1
    assert run["attempt_count"] == 0
    assert run["version_id"] == project["current_version"]["id"]
    assert run["task_id"] is not None

    with Session(api_engine) as db:
        task = db.get(Task, UUID(str(run["task_id"])))
        assert task is not None
        assert task.status is TaskStatus.pending
        assert task.created_by_id == UUID(str(founder["id"]))
        assert task.input_data["media_workflow_run_id"] == run["id"]
        assert task.input_data["workflow_code"] == "WF-MEDIA-05"
        logs = db.scalars(select(TaskLog).where(TaskLog.task_id == task.id)).all()
        assert [log.event_type for log in logs] == ["media.workflow_run.created"]

    body = {
        "workflow_code": "WF-MEDIA-05",
        "project_id": project["id"],
        "idempotency_key": "media-api-run-1",
        "max_retries": 1,
        "timeout_at": "2026-12-31T10:00:00+08:00",
    }
    duplicate = client.post(f"{API}/media/workflow-runs", headers=headers, json=body)
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["id"] == run["id"]

    changed = client.post(
        f"{API}/media/workflow-runs",
        headers=headers,
        json={**body, "workflow_code": "WF-MEDIA-06"},
    )
    assert changed.status_code == 409

    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaWorkflowRun)) == 1
        assert db.scalar(select(func.count()).select_from(Task)) == 1
        assert db.scalar(select(func.count()).select_from(TaskLog)) == 1

    filtered = client.get(
        f"{API}/media/workflow-runs",
        headers=headers,
        params={"project_id": project["id"], "workflow_code": "WF-MEDIA-05", "status": "queued"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == run["id"]

    logs_response = client.get(f"{API}/media/workflow-runs/{run['id']}/logs", headers=headers)
    assert logs_response.status_code == 200
    assert logs_response.json()["total"] == 1

    member, member_headers = _create_member(client, headers)
    assert isinstance(member, dict)
    assert (
        client.get(f"{API}/media/workflow-runs/{run['id']}", headers=member_headers).status_code
        == 403
    )
    assert client.get(f"{API}/media/workflow-runs", headers=member_headers).json()["total"] == 0


def test_workflow_run_success_lifecycle_and_task_sync(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]))

    started = client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers)
    assert started.status_code == 200, started.text
    started_body = started.json()
    assert started_body["status"] == "running"
    assert started_body["attempt_count"] == 1
    assert started_body["started_at"] is not None
    assert _db_task(api_engine, str(run["task_id"])).status is TaskStatus.running

    duplicated_start = client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers)
    assert duplicated_start.status_code == 409

    completed = client.post(
        f"{API}/media/workflow-runs/{run['id']}/complete",
        headers=headers,
        json={"output_summary": {"asset_count": 1}, "cost_usd": "0.125000"},
    )
    assert completed.status_code == 200, completed.text
    completed_body = completed.json()
    assert completed_body["status"] == "succeeded"
    assert completed_body["finished_at"] is not None
    assert Decimal(str(completed_body["cost_usd"])) == Decimal("0.125")
    assert completed_body["output_summary"] == {"asset_count": 1}
    task = _db_task(api_engine, str(run["task_id"]))
    assert task.status is TaskStatus.completed
    assert task.output_data == {"asset_count": 1}
    assert task.completed_at is not None

    logs = client.get(f"{API}/media/workflow-runs/{run['id']}/logs", headers=headers).json()
    assert logs["total"] == 3
    assert {item["event_type"] for item in logs["items"]} == {
        "media.workflow_run.created",
        "media.workflow_run.started",
        "media.workflow_run.succeeded",
    }
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/retry", headers=headers).status_code
        == 409
    )


def test_workflow_run_failure_retry_limit_and_terminal_states(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]), key="media-api-retry-run", max_retries=1)
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers).status_code
        == 200
    )
    failed = client.post(
        f"{API}/media/workflow-runs/{run['id']}/fail",
        headers=headers,
        json={"error_code": "mock_provider_error", "error_message": "模拟失败"},
    )
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == "failed"
    assert failed.json()["error_code"] == "mock_provider_error"
    assert _db_task(api_engine, str(run["task_id"])).status is TaskStatus.failed

    retried = client.post(f"{API}/media/workflow-runs/{run['id']}/retry", headers=headers)
    assert retried.status_code == 200, retried.text
    assert retried.json()["status"] == "queued"
    assert retried.json()["error_code"] is None
    assert _db_task(api_engine, str(run["task_id"])).status is TaskStatus.pending

    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers).status_code
        == 200
    )
    second_start = client.get(f"{API}/media/workflow-runs/{run['id']}", headers=headers)
    assert second_start.json()["attempt_count"] == 2
    assert (
        client.post(
            f"{API}/media/workflow-runs/{run['id']}/fail",
            headers=headers,
            json={"error_code": "second_fail", "error_message": "第二次失败"},
        ).status_code
        == 200
    )
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/retry", headers=headers).status_code
        == 409
    )

    timeout_run = _create_run(
        client,
        headers,
        str(project["id"]),
        workflow_code="WF-MEDIA-02",
        key="media-api-timeout-run",
    )
    assert (
        client.post(
            f"{API}/media/workflow-runs/{timeout_run['id']}/start", headers=headers
        ).status_code
        == 200
    )
    timed_out = client.post(
        f"{API}/media/workflow-runs/{timeout_run['id']}/timeout", headers=headers
    )
    assert timed_out.status_code == 200
    assert timed_out.json()["status"] == "timed_out"
    assert timed_out.json()["error_code"] == "workflow_timeout"
    assert _db_task(api_engine, str(timeout_run["task_id"])).status is TaskStatus.failed

    cancel_run = _create_run(
        client, headers, str(project["id"]), workflow_code="WF-MEDIA-03", key="media-api-cancel-run"
    )
    cancelled = client.post(f"{API}/media/workflow-runs/{cancel_run['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert _db_task(api_engine, str(cancel_run["task_id"])).status is TaskStatus.cancelled
    assert (
        client.post(
            f"{API}/media/workflow-runs/{cancel_run['id']}/start", headers=headers
        ).status_code
        == 409
    )


def test_workflow_run_rejects_wrong_version_and_invalid_transitions(
    client: TestClient,
) -> None:
    _, headers = _bootstrap(client)
    first = _create_project(client, headers, title="项目 A")
    second = _create_project(client, headers, title="项目 B")
    second_version = second["current_version"]
    assert isinstance(second_version, dict)
    mismatch = client.post(
        f"{API}/media/workflow-runs",
        headers=headers,
        json={
            "workflow_code": "WF-MEDIA-05",
            "project_id": first["id"],
            "version_id": second_version["id"],
            "idempotency_key": "wrong-version-key",
        },
    )
    assert mismatch.status_code == 409

    run = _create_run(client, headers, str(first["id"]), key="invalid-transition-key")
    assert (
        client.post(
            f"{API}/media/workflow-runs/{run['id']}/complete",
            headers=headers,
            json={"output_summary": {}, "cost_usd": "0"},
        ).status_code
        == 409
    )
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/fail", headers=headers).status_code
        == 422
    )
    assert client.get(f"{API}/media/workflow-runs/{uuid4()}", headers=headers).status_code == 404


def test_media_api_boundary_validation_and_invalid_json_numbers(
    client: TestClient,
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert (
            client.get(f"{API}/media/projects", headers=headers, params=params).status_code == 422
        )
    assert (
        client.get(
            f"{API}/media/workflow-runs", headers=headers, params={"status": "not-a-status"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"{API}/media/projects",
            headers=headers,
            json=_project_payload(project_number="CLIENT-CANNOT-SET"),
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"{API}/media/projects",
            headers=headers,
            json=_project_payload(target_platforms=[""]),
        ).status_code
        == 422
    )

    run = _create_run(client, headers, str(project["id"]), key="boundary-complete-run")
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers).status_code
        == 200
    )
    url = f"{API}/media/workflow-runs/{run['id']}/complete"
    assert client.post(url, headers=headers, json={"cost_usd": "100000000"}).status_code == 422
    assert client.post(url, headers=headers, json={"cost_usd": "1.1234567"}).status_code == 422
    nan_json = '{"output_summary": {"x": NaN}, "cost_usd": "0"}'
    assert (
        client.post(
            url,
            headers={**headers, "Content-Type": "application/json"},
            content=nan_json,
        ).status_code
        == 422
    )
    still_running = client.get(f"{API}/media/workflow-runs/{run['id']}", headers=headers).json()
    assert still_running["status"] == "running"
    assert (
        client.post(
            url,
            headers=headers,
            json={"output_summary": {"asset_count": 0}, "cost_usd": "0"},
        ).status_code
        == 200
    )


def _workflow_task_snapshot(api_engine: Engine, run_id: str) -> dict[str, object]:
    with Session(api_engine) as db:
        run = db.get(MediaWorkflowRun, UUID(run_id))
        assert run is not None
        task = db.get(Task, run.task_id)
        assert task is not None
        logs = db.scalars(
            select(TaskLog).where(TaskLog.task_id == task.id).order_by(TaskLog.id.asc())
        ).all()
        return {
            "run_status": run.status,
            "run_attempt_count": run.attempt_count,
            "task_status": task.status.value,
            "task_title": task.title,
            "task_description": task.description,
            "task_priority": task.priority,
            "task_output_data": task.output_data,
            "task_result_summary": task.result_summary,
            "task_input_data": task.input_data,
            "task_max_retries": task.max_retries,
            "task_max_model_calls": task.max_model_calls,
            "task_cost_limit_usd": str(task.cost_limit_usd),
            "task_updated_at": task.updated_at.isoformat(),
            "log_count": len(logs),
            "log_events": [
                (log.event_type, log.to_status.value if log.to_status else None) for log in logs
            ],
        }


def _parallel_api_calls(
    api_settings: Settings,
    calls: list[tuple[str, str, dict[str, str], dict[str, object] | None]],
) -> list[dict[str, object]]:
    """Run calls in separate threads, each with its own TestClient and DB session."""

    barrier = threading.Barrier(len(calls))

    def worker(
        call: tuple[str, str, dict[str, str], dict[str, object] | None],
    ) -> dict[str, object]:
        label, method, path, headers, body = call
        with TestClient(create_app(api_settings)) as local_client:
            barrier.wait(timeout=30)
            if body is None:
                response = local_client.request(method, path, headers=headers)
            else:
                response = local_client.request(method, path, headers=headers, json=body)
            try:
                response_body = response.json()
            except ValueError:
                response_body = {"raw": response.text}
            return {
                "label": label,
                "status": response.status_code,
                "body": response_body,
                "thread_id": threading.get_ident(),
            }

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        results = list(pool.map(worker, calls))
    assert len({result["thread_id"] for result in results}) == len(calls)
    return results


def test_workflow_task_patch_rejects_status_and_protected_fields_atomically(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]), key="guard-status-run")
    task_id = str(run["task_id"])
    task_url = f"{API}/tasks/{task_id}"
    before = _workflow_task_snapshot(api_engine, str(run["id"]))
    assert before["task_status"] == "pending"
    assert before["run_status"] == "queued"

    for target_status in TaskStatus:
        response = client.patch(task_url, headers=headers, json={"status": target_status.value})
        assert response.status_code == 409, (target_status.value, response.text)
        detail = response.json()["detail"]
        assert detail["code"] == "workflow_managed_task_field_protected"
        assert detail["fields"] == ["status"]
        assert _workflow_task_snapshot(api_engine, str(run["id"])) == before

    blocked_fields: dict[str, object] = {
        "project_id": project["id"],
        "parent_task_id": task_id,
        "department_id": str(uuid4()),
        "assigned_agent_id": str(uuid4()),
        "workflow_id": str(uuid4()),
        "input_data": {"injected": True},
        "output_data": {"injected": True},
        "result_summary": "injected",
        "max_retries": 20,
        "max_model_calls": 100,
        "cost_limit_usd": "1.00",
    }
    blocked = client.patch(
        task_url,
        headers=headers,
        json={**blocked_fields, "title": "must-not-stick"},
    )
    assert blocked.status_code == 409, blocked.text
    blocked_detail = blocked.json()["detail"]
    assert blocked_detail["code"] == "workflow_managed_task_field_protected"
    assert blocked_detail["fields"] == sorted(blocked_fields)
    assert blocked_detail["allowed_fields"] == ["deadline_at", "description", "priority", "title"]
    assert _workflow_task_snapshot(api_engine, str(run["id"])) == before

    allowed = client.patch(
        task_url,
        headers=headers,
        json={
            "title": "白名单可修改标题",
            "description": "白名单可修改描述",
            "priority": 4,
            "deadline_at": "2027-01-01T00:00:00+08:00",
        },
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["title"] == "白名单可修改标题"
    assert allowed.json()["status"] == "pending"
    after = _workflow_task_snapshot(api_engine, str(run["id"]))
    assert after["task_status"] == "pending"
    assert after["run_status"] == "queued"
    assert after["log_count"] == int(before["log_count"]) + 1


def test_workflow_task_is_blocked_from_other_task_domain_services(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]), key="guard-domain-run")
    task_id = str(run["task_id"])
    before = _workflow_task_snapshot(api_engine, str(run["id"]))
    responses = {
        "manager.plan": client.post(f"{API}/manager/tasks/{task_id}/plan", headers=headers),
        "manager.summarize": client.post(
            f"{API}/manager/tasks/{task_id}/summarize", headers=headers
        ),
        "specialist.run": client.post(
            f"{API}/specialists/tasks/{task_id}/run",
            headers=headers,
            json={"specialist_slug": "specialist-copywriting"},
        ),
        "quality.review": client.post(f"{API}/quality/tasks/{task_id}/review", headers=headers),
    }
    for label, response in responses.items():
        assert response.status_code == 409, (label, response.text)
        assert response.json()["detail"]["code"] == "workflow_managed_task_conflict", label
    assert _workflow_task_snapshot(api_engine, str(run["id"])) == before


def test_normal_task_patch_remains_fully_functional(client: TestClient) -> None:
    _, headers = _bootstrap(client)
    task = client.post(f"{API}/tasks", headers=headers, json={"title": "普通非工作流任务兼容性"})
    assert task.status_code == 201, task.text
    task_id = task.json()["id"]
    changed = client.patch(
        f"{API}/tasks/{task_id}",
        headers=headers,
        json={
            "title": "普通任务仍可更新",
            "status": "completed",
            "result_summary": "普通任务完成",
            "output_data": {"normal": True},
            "priority": 5,
        },
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["title"] == "普通任务仍可更新"
    assert body["status"] == "completed"
    assert body["result_summary"] == "普通任务完成"
    assert body["output_data"] == {"normal": True}

    cancelled = client.post(f"{API}/tasks", headers=headers, json={"title": "普通任务取消兼容性"})
    assert cancelled.status_code == 201
    cancel_response = client.patch(
        f"{API}/tasks/{cancelled.json()['id']}",
        headers=headers,
        json={"status": "cancelled"},
    )
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"


def test_concurrent_new_versions_are_unique_and_have_one_current(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    path = f"{API}/media/projects/{project['id']}/versions"
    calls = [
        (
            f"version-{index}",
            "POST",
            path,
            headers,
            {"manifest": {"schema_version": 1, "worker": index}},
        )
        for index in range(4)
    ]
    results = _parallel_api_calls(api_settings, calls)
    print("CONCURRENCY new_versions threads=4 statuses=", [r["status"] for r in results])
    assert all(r["status"] == 201 for r in results), results
    with Session(api_engine) as db:
        versions = list(
            db.scalars(
                select(MediaVersion).where(MediaVersion.project_id == UUID(str(project["id"])))
            ).all()
        )
        assert sorted(version.version_no for version in versions) == [1, 2, 3, 4, 5]
        assert sum(1 for version in versions if version.is_current) == 1
        assert next(version for version in versions if version.is_current).version_no == 5


def test_concurrent_project_numbers_are_unique(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    calls = [
        (
            f"project-{index}",
            "POST",
            f"{API}/media/projects",
            headers,
            _project_payload(title=f"并发项目编号 {index}", manifest={"worker": index}),
        )
        for index in range(4)
    ]
    results = _parallel_api_calls(api_settings, calls)
    print("CONCURRENCY project_numbers threads=4 statuses=", [r["status"] for r in results])
    assert all(r["status"] == 201 for r in results), results
    numbers = [str(r["body"]["project_number"]) for r in results]
    assert len(set(numbers)) == 4, numbers
    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaProject)) == 4


def test_concurrent_idempotent_workflow_creation_has_one_run(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    payload = {
        "workflow_code": "WF-MEDIA-05",
        "project_id": project["id"],
        "idempotency_key": "concurrent-idempotency-key",
        "max_retries": 1,
    }
    calls = [
        (f"idem-{index}", "POST", f"{API}/media/workflow-runs", headers, payload)
        for index in range(4)
    ]
    results = _parallel_api_calls(api_settings, calls)
    print(
        "CONCURRENCY workflow_idempotency threads=4 statuses=",
        [r["status"] for r in results],
    )
    assert all(r["status"] in {200, 201, 409} for r in results), results
    assert sum(1 for r in results if r["status"] == 201) == 1
    created_ids = {str(r["body"]["id"]) for r in results if r["status"] in {200, 201}}
    assert len(created_ids) == 1
    retry = client.post(f"{API}/media/workflow-runs", headers=headers, json=payload)
    assert retry.status_code == 200
    assert str(retry.json()["id"]) in created_ids
    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaWorkflowRun)) == 1
        assert db.scalar(select(func.count()).select_from(Task)) == 1
        assert db.scalar(select(func.count()).select_from(TaskLog)) == 1


def test_concurrent_workflow_start_has_one_winner(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]), key="concurrent-start-run")
    path = f"{API}/media/workflow-runs/{run['id']}/start"
    results = _parallel_api_calls(
        api_settings, [(f"start-{index}", "POST", path, headers, None) for index in range(4)]
    )
    print("CONCURRENCY workflow_start threads=4 statuses=", [r["status"] for r in results])
    assert [r["status"] for r in results].count(200) == 1
    assert [r["status"] for r in results].count(409) == 3
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(str(run["id"])))
        assert stored_run is not None
        assert stored_run.status == "running"
        assert stored_run.attempt_count == 1
        task = db.get(Task, stored_run.task_id)
        assert task is not None
        assert task.status == TaskStatus.running
        start_logs = db.scalar(
            select(func.count())
            .select_from(TaskLog)
            .where(
                TaskLog.task_id == task.id,
                TaskLog.event_type == "media.workflow_run.started",
            )
        )
        assert start_logs == 1


def test_concurrent_workflow_complete_has_one_winner(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, str(project["id"]), key="concurrent-complete-run")
    assert (
        client.post(f"{API}/media/workflow-runs/{run['id']}/start", headers=headers).status_code
        == 200
    )
    path = f"{API}/media/workflow-runs/{run['id']}/complete"
    calls = [
        (
            f"complete-{index}",
            "POST",
            path,
            headers,
            {"output_summary": {"worker": index}, "cost_usd": "0"},
        )
        for index in range(4)
    ]
    results = _parallel_api_calls(api_settings, calls)
    print("CONCURRENCY workflow_complete threads=4 statuses=", [r["status"] for r in results])
    assert [r["status"] for r in results].count(200) == 1
    assert [r["status"] for r in results].count(409) == 3
    winner = next(r for r in results if r["status"] == 200)
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(str(run["id"])))
        assert stored_run is not None
        assert stored_run.status == "succeeded"
        assert stored_run.output_summary == winner["body"]["output_summary"]
        task = db.get(Task, stored_run.task_id)
        assert task is not None
        assert task.status == TaskStatus.completed
        success_logs = db.scalar(
            select(func.count())
            .select_from(TaskLog)
            .where(
                TaskLog.task_id == task.id,
                TaskLog.event_type == "media.workflow_run.succeeded",
            )
        )
        assert success_logs == 1


def test_concurrent_task_patch_and_workflow_transition_keep_consistency(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)
    start_run = _create_run(client, headers, str(project["id"]), key="patch-vs-start-run")
    start_results = _parallel_api_calls(
        api_settings,
        [
            (
                "workflow-start",
                "POST",
                f"{API}/media/workflow-runs/{start_run['id']}/start",
                headers,
                None,
            ),
            (
                "task-patch",
                "PATCH",
                f"{API}/tasks/{start_run['task_id']}",
                headers,
                {"status": "completed"},
            ),
        ],
    )
    print(
        "CONCURRENCY task_patch_vs_start threads=2 statuses=",
        {r["label"]: r["status"] for r in start_results},
    )
    start_result = next(r for r in start_results if r["label"] == "workflow-start")
    patch_result = next(r for r in start_results if r["label"] == "task-patch")
    assert start_result["status"] == 200
    assert patch_result["status"] == 409
    assert patch_result["body"]["detail"]["code"] == "workflow_managed_task_field_protected"
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(str(start_run["id"])))
        assert stored_run is not None and stored_run.status == "running"
        task = db.get(Task, stored_run.task_id)
        assert task is not None and task.status == TaskStatus.running

    complete_run = _create_run(client, headers, str(project["id"]), key="patch-vs-complete-run")
    assert (
        client.post(
            f"{API}/media/workflow-runs/{complete_run['id']}/start", headers=headers
        ).status_code
        == 200
    )
    complete_results = _parallel_api_calls(
        api_settings,
        [
            (
                "workflow-complete",
                "POST",
                f"{API}/media/workflow-runs/{complete_run['id']}/complete",
                headers,
                {"output_summary": {"race": "complete"}, "cost_usd": "0"},
            ),
            (
                "task-patch",
                "PATCH",
                f"{API}/tasks/{complete_run['task_id']}",
                headers,
                {"status": "cancelled"},
            ),
        ],
    )
    print(
        "CONCURRENCY task_patch_vs_complete threads=2 statuses=",
        {r["label"]: r["status"] for r in complete_results},
    )
    assert next(r for r in complete_results if r["label"] == "workflow-complete")["status"] == 200
    complete_patch = next(r for r in complete_results if r["label"] == "task-patch")
    assert complete_patch["status"] == 409
    assert complete_patch["body"]["detail"]["code"] == "workflow_managed_task_field_protected"
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(str(complete_run["id"])))
        assert stored_run is not None and stored_run.status == "succeeded"
        task = db.get(Task, stored_run.task_id)
        assert task is not None and task.status == TaskStatus.completed


def test_workflow_lifecycle_keeps_task_and_tasklog_synchronized(
    client: TestClient, api_engine: Engine
) -> None:
    _, headers = _bootstrap(client)
    project = _create_project(client, headers)

    succeeded = _create_run(client, headers, str(project["id"]), key="lifecycle-sued-run")
    assert (
        client.post(
            f"{API}/media/workflow-runs/{succeeded['id']}/start", headers=headers
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"{API}/media/workflow-runs/{succeeded['id']}/complete",
            headers=headers,
            json={"output_summary": {"ok": True}, "cost_usd": "0"},
        ).status_code
        == 200
    )
    success_state = _workflow_task_snapshot(api_engine, str(succeeded["id"]))
    assert success_state["run_status"] == "succeeded"
    assert success_state["task_status"] == "completed"
    assert [event for event, _ in success_state["log_events"]] == [
        "media.workflow_run.created",
        "media.workflow_run.started",
        "media.workflow_run.succeeded",
    ]

    failed_run = _create_run(client, headers, str(project["id"]), key="lifecycle-failed-run")
    assert (
        client.post(
            f"{API}/media/workflow-runs/{failed_run['id']}/start", headers=headers
        ).status_code
        == 200
    )
    failed = client.post(
        f"{API}/media/workflow-runs/{failed_run['id']}/fail",
        headers=headers,
        json={"error_code": "lifecycle_error", "error_message": "失败路径回归"},
    )
    assert failed.status_code == 200
    failure_state = _workflow_task_snapshot(api_engine, str(failed_run["id"]))
    assert failure_state["run_status"] == "failed"
    assert failure_state["task_status"] == "failed"
    assert failure_state["log_events"][-1][0] == "media.workflow_run.failed"

    queued_cancel = _create_run(client, headers, str(project["id"]), key="lifecycle-cancel-queued")
    assert (
        client.post(
            f"{API}/media/workflow-runs/{queued_cancel['id']}/cancel", headers=headers
        ).status_code
        == 200
    )
    queued_cancel_state = _workflow_task_snapshot(api_engine, str(queued_cancel["id"]))
    assert queued_cancel_state["run_status"] == "cancelled"
    assert queued_cancel_state["task_status"] == "cancelled"

    running_cancel = _create_run(
        client, headers, str(project["id"]), key="lifecycle-cancel-running"
    )
    assert (
        client.post(
            f"{API}/media/workflow-runs/{running_cancel['id']}/start", headers=headers
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"{API}/media/workflow-runs/{running_cancel['id']}/cancel", headers=headers
        ).status_code
        == 200
    )
    running_cancel_state = _workflow_task_snapshot(api_engine, str(running_cancel["id"]))
    assert running_cancel_state["run_status"] == "cancelled"
    assert running_cancel_state["task_status"] == "cancelled"

    queued_fail = _create_run(client, headers, str(project["id"]), key="lifecycle-fail-queued")
    denied = client.post(
        f"{API}/media/workflow-runs/{queued_fail['id']}/fail",
        headers=headers,
        json={"error_code": "invalid", "error_message": "原设计只允许 running fail"},
    )
    assert denied.status_code == 409
    queued_fail_state = _workflow_task_snapshot(api_engine, str(queued_fail["id"]))
    assert queued_fail_state["run_status"] == "queued"
    assert queued_fail_state["task_status"] == "pending"


def test_media_route_permission_matrix_blocks_unauth_and_cross_owner(
    client: TestClient,
) -> None:
    _founder, founder_headers = _bootstrap(client)
    _member, member_headers = _create_member(client, founder_headers)
    project = _create_project(client, founder_headers)
    version = project["current_version"]
    assert isinstance(version, dict)
    run = _create_run(client, founder_headers, str(project["id"]), key="permission-matrix-run")
    project_path = f"{API}/media/projects/{project['id']}"
    version_path = f"{API}/media/versions/{version['id']}"
    run_path = f"{API}/media/workflow-runs/{run['id']}"

    unauthenticated = [
        ("GET", f"{API}/media/projects", None),
        ("POST", f"{API}/media/projects", _project_payload(title="不应被匿名创建")),
        ("GET", project_path, None),
        ("GET", project_path + "/versions", None),
        ("POST", project_path + "/versions", {"manifest": {"schema_version": 1}}),
        ("GET", version_path, None),
        (
            "POST",
            f"{API}/media/workflow-runs",
            {
                "workflow_code": "WF-MEDIA-05",
                "project_id": project["id"],
                "idempotency_key": "unauth",
            },
        ),
        ("GET", f"{API}/media/workflow-runs", None),
        ("GET", run_path, None),
        ("GET", run_path + "/logs", None),
        ("POST", run_path + "/start", None),
        ("POST", run_path + "/complete", {"cost_usd": "0"}),
        ("POST", run_path + "/fail", {"error_code": "x", "error_message": "x"}),
        ("POST", run_path + "/timeout", None),
        ("POST", run_path + "/cancel", None),
        ("POST", run_path + "/retry", None),
    ]
    for method, path, body in unauthenticated:
        response = (
            client.request(method, path, json=body)
            if body is not None
            else client.request(method, path)
        )
        assert response.status_code == 401, (method, path, response.status_code, response.text)

    cross_user = [
        ("GET", project_path, None),
        ("GET", project_path + "/versions", None),
        ("POST", project_path + "/versions", {"manifest": {"schema_version": 1}}),
        ("GET", version_path, None),
        (
            "POST",
            f"{API}/media/workflow-runs",
            {
                "workflow_code": "WF-MEDIA-05",
                "project_id": project["id"],
                "idempotency_key": "cross-user",
            },
        ),
        ("GET", run_path, None),
        ("GET", run_path + "/logs", None),
        ("POST", run_path + "/start", None),
        ("POST", run_path + "/complete", {"cost_usd": "0"}),
        ("POST", run_path + "/fail", {"error_code": "x", "error_message": "x"}),
        ("POST", run_path + "/timeout", None),
        ("POST", run_path + "/cancel", None),
        ("POST", run_path + "/retry", None),
        ("GET", f"{API}/tasks/{run['task_id']}", None),
        ("GET", f"{API}/tasks/{run['task_id']}/logs", None),
        ("GET", f"{API}/logs?task_id={run['task_id']}", None),
    ]
    for method, path, body in cross_user:
        response = (
            client.request(method, path, headers=member_headers, json=body)
            if body is not None
            else client.request(method, path, headers=member_headers)
        )
        assert response.status_code == 403, (method, path, response.status_code, response.text)

    member_projects = client.get(f"{API}/media/projects", headers=member_headers)
    assert member_projects.status_code == 200
    assert member_projects.json()["total"] == 0
    member_runs = client.get(
        f"{API}/media/workflow-runs", headers=member_headers, params={"project_id": project["id"]}
    )
    assert member_runs.status_code == 200
    assert member_runs.json()["total"] == 0
    member_global_logs = client.get(f"{API}/logs", headers=member_headers)
    assert member_global_logs.status_code == 200
    assert member_global_logs.json()["total"] == 0
