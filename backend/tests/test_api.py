from __future__ import annotations

import os
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.models import User
from ai_company.main import create_app
from ai_company.security import create_access_token, verify_password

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
    "email": "founder@example.com",
    "display_name": "测试创始人",
    "password": "FounderPass123!",
}
MEMBER = {
    "email": "member@example.com",
    "display_name": "测试成员",
    "password": "MemberPass123!",
}
DOMAIN_TABLES = (
    "auth_login_throttles",
    "model_budget_adjustments",
    "model_budget_reservations",
    "model_budget_days",
    "task_logs",
    "outputs",
    "approvals",
    "errors",
    "performance",
    "model_usage",
    "tasks",
    "agent_tools",
    "knowledge_docs",
    "workflows",
    "projects",
    "agents",
    "system_settings",
    "users",
    "departments",
)


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="api-test-jwt-secret-" + "z" * 40,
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
    app = create_app(api_settings)
    with TestClient(app) as test_client:
        yield test_client


def _truncate_domain_tables(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {', '.join(DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
        )


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    _truncate_domain_tables(api_engine)
    try:
        yield
    finally:
        _truncate_domain_tables(api_engine)


def _bootstrap(client: TestClient) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    user = response.json()
    token = client.post(
        f"{API}/auth/login",
        json={"email": FOUNDER["email"], "password": FOUNDER["password"]},
    )
    assert token.status_code == 200, token.text
    return user, {"Authorization": f"Bearer {token.json()['access_token']}"}


def _create_member(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str = "member@example.com",
    role: str = "member",
) -> tuple[dict[str, object], dict[str, str]]:
    response = client.post(
        f"{API}/users",
        headers=admin_headers,
        json={**MEMBER, "email": email, "role": role},
    )
    assert response.status_code == 201, response.text
    login = client.post(f"{API}/auth/login", json={"email": email, "password": MEMBER["password"]})
    assert login.status_code == 200, login.text
    return response.json(), {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_agent(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    response = client.post(
        f"{API}/agents",
        headers=headers,
        json={
            "name": "市场调研智能体",
            "slug": "market-research",
            "description": "阶段 3 测试智能体",
            "agent_type": "specialist",
            "model_provider": "deepseek",
            "model_name": "deepseek-flash",
            "max_calls_per_task": 10,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_task(
    client: TestClient,
    headers: dict[str, str],
    *,
    title: str = "测试任务",
    payload_extra: dict[str, object] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": title,
        "description": "阶段 3 API 测试",
        "priority": 2,
        "input_data": {"topic": "AI market"},
        "deadline_at": "2026-12-31T10:00:00+08:00",
    }
    if payload_extra:
        payload.update(payload_extra)
    response = client.post(f"{API}/tasks", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_root_are_available(client: TestClient) -> None:
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["health"] == "/api/v1/health"

    response = client.get(f"{API}/health")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ok"


def test_bootstrap_login_me_and_password_hashing(client: TestClient, api_engine: Engine) -> None:
    assert client.get(f"{API}/auth/me").status_code == 401
    user = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert user.status_code == 201, user.text
    body = user.json()
    assert body["role"] == "founder"
    assert body["email"] == FOUNDER["email"]
    assert "password" not in body and "password_hash" not in body

    assert (
        client.post(
            f"{API}/auth/bootstrap", json={**FOUNDER, "email": "other@example.com"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"{API}/auth/login",
            json={"email": FOUNDER["email"], "password": "wrong-password"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"{API}/auth/login",
            json={"email": "missing@example.com", "password": FOUNDER["password"]},
        ).status_code
        == 401
    )

    token_response = client.post(
        f"{API}/auth/login",
        json={"email": FOUNDER["email"], "password": FOUNDER["password"]},
    )
    assert token_response.status_code == 200, token_response.text
    token_body = token_response.json()
    assert token_body["token_type"] == "bearer"
    assert token_body["expires_in_minutes"] == 60
    me = client.get(
        f"{API}/auth/me",
        headers={"Authorization": f"Bearer {token_body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]

    with Session(api_engine) as session:
        saved = session.scalar(select(User).where(User.email == FOUNDER["email"]))
        assert saved is not None
        assert saved.password_hash is not None
        assert saved.password_hash != FOUNDER["password"]
        assert verify_password(FOUNDER["password"], saved.password_hash)


def test_missing_invalid_wrongly_signed_and_expired_tokens_are_rejected(
    client: TestClient, api_settings: Settings
) -> None:
    user, _ = _bootstrap(client)
    user_id = user["id"]
    assert isinstance(user_id, str)
    from uuid import UUID

    wrong_secret = api_settings.model_copy(
        update={"jwt_secret": "different-api-test-secret-" + "w" * 40}
    )
    expired = create_access_token(
        UUID(user_id),
        "founder",
        api_settings,
        now=datetime.now(UTC) - timedelta(minutes=5),
        expires_delta=timedelta(seconds=-1),
    )
    wrong_signature = create_access_token(UUID(user_id), "founder", wrong_secret)
    for token in (None, "not-a-jwt", wrong_signature, expired):
        headers = {} if token is None else {"Authorization": f"Bearer {token}"}
        response = client.get(f"{API}/auth/me", headers=headers)
        assert response.status_code == 401, (token, response.text)


def test_founder_creates_users_and_member_cannot_manage_users(client: TestClient) -> None:
    _, founder_headers = _bootstrap(client)
    member_user, member_headers = _create_member(client, founder_headers)
    assert member_user["role"] == "member"

    duplicate = client.post(
        f"{API}/users", headers=founder_headers, json={**MEMBER, "role": "member"}
    )
    assert duplicate.status_code == 409

    denied = client.post(
        f"{API}/users",
        headers=member_headers,
        json={**MEMBER, "email": "another@example.com", "role": "member"},
    )
    assert denied.status_code == 403

    admin_user = client.post(
        f"{API}/users",
        headers=founder_headers,
        json={**MEMBER, "email": "admin@example.com", "role": "admin"},
    )
    assert admin_user.status_code == 201, admin_user.text
    admin_login = client.post(
        f"{API}/auth/login",
        json={"email": "admin@example.com", "password": MEMBER["password"]},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    admin_denied = client.post(
        f"{API}/users",
        headers=admin_headers,
        json={**MEMBER, "email": "another-admin@example.com", "role": "admin"},
    )
    assert admin_denied.status_code == 403


def test_agent_create_list_get_validation_and_permissions(client: TestClient) -> None:
    _, founder_headers = _bootstrap(client)
    _, member_headers = _create_member(client, founder_headers)
    created = _create_agent(client, founder_headers)
    assert created["slug"] == "market-research"
    assert created["agent_type"] == "specialist"

    listed = client.get(f"{API}/agents", headers=member_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == created["id"]
    assert client.get(f"{API}/agents/{created['id']}", headers=member_headers).status_code == 200

    denied = client.post(
        f"{API}/agents",
        headers=member_headers,
        json={"name": "无权限", "slug": "no-permission"},
    )
    assert denied.status_code == 403
    duplicate = client.post(
        f"{API}/agents",
        headers=founder_headers,
        json={"name": "另一个名字", "slug": "market-research"},
    )
    assert duplicate.status_code == 409
    invalid = client.post(
        f"{API}/agents",
        headers=founder_headers,
        json={"name": "错误类型", "slug": "bad-type", "agent_type": "unknown"},
    )
    assert invalid.status_code == 422
    assert (
        client.get(
            f"{API}/agents/00000000-0000-0000-0000-000000000000", headers=member_headers
        ).status_code
        == 404
    )


def test_task_numbering_visibility_and_filtering(client: TestClient) -> None:
    founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_member(client, founder_headers)
    first = _create_task(client, founder_headers, title="  第一项市场调研  ")
    second = _create_task(client, founder_headers, title="第二项市场调研")
    third = _create_task(client, member_headers, title="成员自己的任务")

    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    prefix = f"TASK-{today:%Y%m%d}-"
    assert first["task_number"] == prefix + "0001"
    assert second["task_number"] == prefix + "0002"
    assert third["task_number"] == prefix + "0003"
    assert first["title"] == "第一项市场调研"
    assert first["status"] == "pending"
    assert first["created_by_id"] == founder["id"]
    assert Decimal(str(first["cost_limit_usd"])) == Decimal("0")
    assert first["max_model_calls"] == 10
    assert third["created_by_id"] == member["id"]
    assert re.fullmatch(r"TASK-\d{8}-\d{4}", first["task_number"])

    founder_list = client.get(f"{API}/tasks", headers=founder_headers)
    member_list = client.get(f"{API}/tasks", headers=member_headers)
    assert founder_list.status_code == 200
    assert founder_list.json()["total"] == 3
    assert member_list.status_code == 200
    assert member_list.json()["total"] == 1
    assert member_list.json()["items"][0]["id"] == third["id"]

    filtered = client.get(f"{API}/tasks?status=pending&limit=2&offset=0", headers=founder_headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 3
    assert len(filtered.json()["items"]) == 2
    assert (
        client.get(f"{API}/tasks?status=no-such-status", headers=founder_headers).status_code == 422
    )
    assert client.get(f"{API}/tasks?limit=0", headers=founder_headers).status_code == 422

    assert client.get(f"{API}/tasks/{first['id']}", headers=member_headers).status_code == 403
    assert client.get(f"{API}/tasks/{third['id']}", headers=founder_headers).status_code == 200
    assert (
        client.get(
            f"{API}/tasks/00000000-0000-0000-0000-000000000000", headers=founder_headers
        ).status_code
        == 404
    )


def test_task_patch_audit_logging_and_access_control(client: TestClient) -> None:
    founder, founder_headers = _bootstrap(client)
    _, member_headers = _create_member(client, founder_headers)
    agent = _create_agent(client, founder_headers)
    task = _create_task(client, founder_headers)
    task_url = f"{API}/tasks/{task['id']}"

    changed = client.patch(task_url, headers=founder_headers, json={"title": "更新后的任务"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["title"] == "更新后的任务"
    changed = client.patch(task_url, headers=founder_headers, json={"status": "analyzing"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["status"] == "analyzing"
    changed = client.patch(
        task_url, headers=founder_headers, json={"assigned_agent_id": agent["id"]}
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["assigned_agent_id"] == agent["id"]

    logs = client.get(f"{task_url}/logs", headers=founder_headers)
    assert logs.status_code == 200, logs.text
    payload = logs.json()
    assert payload["total"] == 4
    events = [item["event_type"] for item in payload["items"]]
    assert events == ["task.created", "task.updated", "task.status_changed", "task.updated"]
    status_log = payload["items"][2]
    assert status_log["from_status"] == "pending"
    assert status_log["to_status"] == "analyzing"
    assert status_log["message"] == "任务状态从 pending 变更为 analyzing"

    global_logs = client.get(f"{API}/logs?task_id={task['id']}&level=info", headers=founder_headers)
    assert global_logs.status_code == 200
    assert global_logs.json()["total"] == 4
    assert client.get(f"{API}/logs?level=impossible", headers=founder_headers).status_code == 422

    assert client.patch(task_url, headers=member_headers, json={"title": "越权"}).status_code == 403
    assert client.get(f"{task_url}/logs", headers=member_headers).status_code == 403
    assert client.get(f"{API}/logs?task_id={task['id']}", headers=member_headers).status_code == 403
    assert client.patch(task_url, headers=founder_headers, json={}).status_code == 422
    assert client.patch(task_url, headers=founder_headers, json={"title": None}).status_code == 422
    assert (
        client.patch(
            task_url,
            headers=founder_headers,
            json={"assigned_agent_id": "00000000-0000-0000-0000-000000000000"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            task_url, headers=founder_headers, json={"parent_task_id": task["id"]}
        ).status_code
        == 422
    )

    member_own = _create_task(client, member_headers, title="成员任务")
    member_patch = client.patch(
        f"{API}/tasks/{member_own['id']}", headers=member_headers, json={"priority": 4}
    )
    assert member_patch.status_code == 200
    assert member_patch.json()["priority"] == 4


def test_weak_passwords_and_invalid_bootstrap_inputs_are_rejected(client: TestClient) -> None:
    bad_password = client.post(f"{API}/auth/bootstrap", json={**FOUNDER, "password": "short"})
    assert bad_password.status_code == 422
    bad_email = client.post(f"{API}/auth/bootstrap", json={**FOUNDER, "email": "not-an-email"})
    assert bad_email.status_code == 422
    unknown_field = client.post(f"{API}/auth/bootstrap", json={**FOUNDER, "is_admin": True})
    assert unknown_field.status_code == 422
    assert client.get(f"{API}/auth/me").status_code == 401
