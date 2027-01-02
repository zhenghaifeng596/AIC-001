from __future__ import annotations

import hashlib
import json
import os
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company import services
from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.enums import MediaVersionStatus, TaskStatus
from ai_company.db.models import MediaApproval, MediaVersion, MediaWorkflowRun, Task, TaskLog
from ai_company.main import create_app

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="需要已迁移的隔离 PostgreSQL 测试库"),
]

FOUNDER = {
    "email": "a3-founder@example.com",
    "display_name": "A3文本工作流创始人",
    "password": "A3FounderPass123!",
}
MEMBER = {
    "email": "a3-member@example.com",
    "display_name": "A3文本工作流普通成员",
    "password": "A3MemberPass123!",
}
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="a3-text-test-jwt-secret-" + "t" * 40,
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


@pytest.fixture(autouse=True)
def clean_test_database(api_engine: Engine) -> Iterator[None]:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    statement = f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"
    with api_engine.begin() as connection:
        connection.execute(text(statement))
    try:
        yield
    finally:
        with api_engine.begin() as connection:
            connection.execute(text(statement))


def _login(client: TestClient, payload: dict[str, str]) -> dict[str, str]:
    response = client.post(
        f"{API}/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _bootstrap(client: TestClient) -> dict[str, str]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    return _login(client, FOUNDER)


def _create_member(client: TestClient, admin_headers: dict[str, str]) -> dict[str, str]:
    response = client.post(f"{API}/users", headers=admin_headers, json={**MEMBER, "role": "member"})
    assert response.status_code == 201, response.text
    return _login(client, MEMBER)


def _manifest(**overrides):
    value = {
        "schema_version": 1,
        "input_text": "为通勤上班族写一段精简的AI日程助手发布文案，强调节省时间。",
        "audience": "通勤上班族",
        "tone": "简洁、可信",
        "keep_nested": {"tag": "原始输入必须保留", "values": [1, 2, 3]},
    }
    value.update(overrides)
    return value


def _create_project(client: TestClient, headers: dict[str, str], manifest=None) -> dict:
    payload = {
        "title": "A3 AI日程助手文案",
        "brief": "A3最小文本工作流：根据真实输入生成可审核文案。",
        "target_platforms": ["mock_platform"],
        "manifest": manifest if manifest is not None else _manifest(),
    }
    response = client.post(f"{API}/media/projects", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_run(
    client: TestClient,
    headers: dict[str, str],
    project: dict,
    *,
    key: str = "a3-text-run-1",
    workflow_code: str = "WF-MEDIA-03",
) -> dict:
    response = client.post(
        f"{API}/media/workflow-runs",
        headers=headers,
        json={
            "workflow_code": workflow_code,
            "project_id": project["id"],
            "version_id": project["current_version"]["id"],
            "idempotency_key": key,
            "max_retries": 1,
            "timeout_at": "2026-12-31T10:00:00+08:00",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _start(client: TestClient, headers: dict[str, str], run_id: str) -> dict:
    response = client.post(f"{API}/media/workflow-runs/{run_id}/start", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _execute(client: TestClient, headers: dict[str, str], run_id: str):
    return client.post(f"{API}/media/workflow-runs/{run_id}/execute-text", headers=headers)


def _canonical_sha(manifest: dict[str, object]) -> str:
    data = json.dumps(
        manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _event_types(api_engine: Engine, task_id: str) -> list[str]:
    with Session(api_engine) as db:
        rows = db.scalars(
            select(TaskLog).where(TaskLog.task_id == UUID(task_id)).order_by(TaskLog.id)
        ).all()
        return [row.event_type for row in rows]


def test_success_persists_awaiting_approval_and_preserves_input(client, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    version_id = project["current_version"]["id"]
    initial_manifest = project["current_version"]["manifest"]
    initial_sha = project["current_version"]["manifest_sha256"]
    run = _create_run(client, headers, project)
    task_id = run["task_id"]
    assert run["status"] == "queued"

    started = _start(client, headers, run["id"])
    assert started["status"] == "running"
    response = _execute(client, headers, run["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["workflow_code"] == "WF-MEDIA-03"
    assert Decimal(str(body["cost_usd"])) == Decimal("0")
    assert body["output_summary"]["is_real_ai_generated"] is False
    assert body["output_summary"]["media_version_status"] == "awaiting_approval"

    # Required acceptance: read the actual PostgreSQL rows, not only API output.
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        stored_task = db.get(Task, UUID(task_id))
        stored_version = db.get(MediaVersion, UUID(version_id))
        assert stored_run is not None and stored_task is not None and stored_version is not None
        assert stored_run.status == "succeeded"
        assert stored_task.status is TaskStatus.completed
        assert stored_version.status is MediaVersionStatus.awaiting_approval
        assert stored_version.is_current is True
        assert stored_run.task_id == stored_task.id
        assert stored_task.completed_at is not None
        assert stored_run.finished_at is not None
        # Original input keys preserved, only the result namespace added.
        assert stored_version.manifest == {
            **initial_manifest,
            "text_workflow": stored_version.manifest["text_workflow"],
        }
        assert stored_version.manifest_sha256 == _canonical_sha(stored_version.manifest)
        assert stored_version.manifest_sha256 != initial_sha
        assert stored_version.manifest["input_text"] == initial_manifest["input_text"]
        assert stored_version.manifest["keep_nested"] == initial_manifest["keep_nested"]
        assert stored_version.manifest["text_workflow"]["input_manifest_sha256"] == initial_sha
        assert stored_version.manifest["text_workflow"]["is_real_ai_generated"] is False
        assert "A3 AI日程助手文案" in stored_version.manifest["text_workflow"]["text"]["body"]
        assert db.scalar(select(func.count()).select_from(MediaVersion)) == 1
        assert db.scalar(select(func.count()).select_from(MediaApproval)) == 0

    assert _event_types(api_engine, task_id) == [
        "media.workflow_run.created",
        "media.workflow_run.started",
        "text_workflow.step_started",
        "text_workflow.quality_passed",
        "text_workflow.awaiting_approval",
        "media.workflow_run.succeeded",
    ]
    # Read APIs return the persisted result/state.
    assert (
        client.get(f"{API}/media/workflow-runs/{run['id']}", headers=headers).json()[
            "output_summary"
        ]["text_result"]["body"]
        == body["output_summary"]["text_result"]["body"]
    )
    version_get = client.get(f"{API}/media/versions/{version_id}", headers=headers)
    assert version_get.status_code == 200
    assert version_get.json()["status"] == "awaiting_approval"
    assert version_get.json()["manifest_sha256"] == _canonical_sha(version_get.json()["manifest"])
    logs = client.get(f"{API}/media/workflow-runs/{run['id']}/logs", headers=headers)
    assert logs.status_code == 200
    assert any(
        item["event_type"] == "text_workflow.awaiting_approval" for item in logs.json()["items"]
    )


def test_idempotent_retries_do_not_duplicate_runs_versions_or_approvals(client, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, project)
    _start(client, headers, run["id"])
    assert _execute(client, headers, run["id"]).status_code == 200
    before_logs = _event_types(api_engine, run["task_id"])

    # Existing create idempotency: same key+input returns the same run, HTTP 200.
    repeat = client.post(
        f"{API}/media/workflow-runs",
        headers=headers,
        json={
            "workflow_code": "WF-MEDIA-03",
            "project_id": project["id"],
            "version_id": project["current_version"]["id"],
            "idempotency_key": "a3-text-run-1",
            "max_retries": 1,
            "timeout_at": "2026-12-31T10:00:00+08:00",
        },
    )
    assert repeat.status_code == 200, repeat.text
    assert repeat.json()["id"] == run["id"]
    # Re-execution after success is rejected and must not add state/logs.
    assert _execute(client, headers, run["id"]).status_code == 409
    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(MediaWorkflowRun)) == 1
        assert db.scalar(select(func.count()).select_from(MediaVersion)) == 1
        assert db.scalar(select(func.count()).select_from(MediaApproval)) == 0
    assert _event_types(api_engine, run["task_id"]) == before_logs


def test_invalid_text_fails_without_awaiting_approval(client, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers, manifest=_manifest(input_text=""))
    run = _create_run(client, headers, project, key="a3-invalid-input")
    _start(client, headers, run["id"])
    response = _execute(client, headers, run["id"])
    assert response.status_code == 422, response.text
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        stored_task = db.get(Task, UUID(run["task_id"]))
        stored_version = db.get(MediaVersion, UUID(project["current_version"]["id"]))
        assert stored_run is not None and stored_task is not None and stored_version is not None
        assert stored_run.status == "failed"
        assert stored_task.status is TaskStatus.failed
        assert stored_version.status is MediaVersionStatus.revision_required
        assert "text_workflow" not in stored_version.manifest
        assert stored_version.manifest_sha256 == project["current_version"]["manifest_sha256"]
        assert db.scalar(select(func.count()).select_from(MediaApproval)) == 0
    assert "media.workflow_run.failed" in _event_types(api_engine, run["task_id"])
    assert "text_workflow.awaiting_approval" not in _event_types(api_engine, run["task_id"])


def test_execute_requires_running_and_correct_workflow(client, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    queued = _create_run(client, headers, project, key="a3-queued")
    assert _execute(client, headers, queued["id"]).status_code == 409
    assert _event_types(api_engine, queued["task_id"]) == ["media.workflow_run.created"]

    other_project = _create_project(client, headers)
    wrong = _create_run(
        client, headers, other_project, key="a3-wrong-code", workflow_code="WF-MEDIA-05"
    )
    _start(client, headers, wrong["id"])
    assert _execute(client, headers, wrong["id"]).status_code == 409
    with Session(api_engine) as db:
        stored = db.get(MediaWorkflowRun, UUID(wrong["id"]))
        assert stored is not None and stored.status == "running"


def test_permissions_block_unauthenticated_and_nonowner(client, api_engine):
    headers = _bootstrap(client)
    member_headers = _create_member(client, headers)
    project = _create_project(client, headers)
    run = _create_run(client, headers, project)
    _start(client, headers, run["id"])
    assert _execute(client, {}, run["id"]).status_code in {401, 403}
    assert _execute(client, member_headers, run["id"]).status_code == 403
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        stored_version = db.get(MediaVersion, UUID(project["current_version"]["id"]))
        assert stored_run is not None and stored_run.status == "running"
        assert stored_version is not None and stored_version.status is MediaVersionStatus.draft


def test_concurrent_execute_has_one_winner(client, api_settings, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, project, key="a3-concurrent")
    _start(client, headers, run["id"])
    path = f"{API}/media/workflow-runs/{run['id']}/execute-text"
    barrier = threading.Barrier(4)

    def call(_: int):
        with TestClient(create_app(api_settings)) as local_client:
            barrier.wait(timeout=30)
            return local_client.post(path, headers=headers).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(call, range(4)))
    assert statuses.count(200) == 1
    assert statuses.count(409) == 3
    assert _event_types(api_engine, run["task_id"]).count("media.workflow_run.succeeded") == 1
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        stored_version = db.get(MediaVersion, UUID(project["current_version"]["id"]))
        assert stored_run is not None and stored_run.status == "succeeded"
        assert stored_version is not None
        assert stored_version.status is MediaVersionStatus.awaiting_approval
        assert db.scalar(select(func.count()).select_from(MediaApproval)) == 0


def test_execute_transaction_rollback_preserves_original_manifest(client, api_engine, monkeypatch):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    version_id = project["current_version"]["id"]
    run = _create_run(client, headers, project, key="a3-rollback")
    _start(client, headers, run["id"])
    before_logs = _event_types(api_engine, run["task_id"])

    def fail_transition(*args, **kwargs):
        raise RuntimeError("injected terminal transition failure")

    monkeypatch.setattr(services.text_workflow, "transition_workflow_run", fail_transition)
    response = _execute(client, headers, run["id"])
    assert response.status_code == 500
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        stored_task = db.get(Task, UUID(run["task_id"]))
        stored_version = db.get(MediaVersion, UUID(version_id))
        assert stored_run is not None and stored_run.status == "running"
        assert stored_task is not None and stored_task.status is TaskStatus.running
        assert stored_version is not None
        assert stored_version.status is MediaVersionStatus.draft
        assert stored_version.manifest == project["current_version"]["manifest"]
        assert stored_version.manifest_sha256 == project["current_version"]["manifest_sha256"]
        assert db.scalar(select(func.count()).select_from(MediaApproval)) == 0
    assert _event_types(api_engine, run["task_id"]) == before_logs


def test_success_has_one_matching_task_and_success_log_for_run(client, api_engine):
    headers = _bootstrap(client)
    project = _create_project(client, headers)
    run = _create_run(client, headers, project, key="a3-link-integrity")
    _start(client, headers, run["id"])
    assert _execute(client, headers, run["id"]).status_code == 200
    with Session(api_engine) as db:
        stored_run = db.get(MediaWorkflowRun, UUID(run["id"]))
        assert stored_run is not None and stored_run.task_id is not None
        stored_task = db.get(Task, stored_run.task_id)
        assert stored_task is not None
        assert stored_task.id == UUID(run["task_id"])
        assert stored_run.task_id == stored_task.id
        logs = list(
            db.scalars(
                select(TaskLog).where(TaskLog.task_id == stored_task.id).order_by(TaskLog.id)
            ).all()
        )
        assert logs
        assert all(log.task_id == stored_task.id for log in logs)
        assert sum(log.event_type == "text_workflow.awaiting_approval" for log in logs) == 1
        assert sum(log.event_type == "media.workflow_run.succeeded" for log in logs) == 1
