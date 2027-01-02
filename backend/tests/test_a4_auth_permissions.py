from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.models import AuthLoginThrottle, Project, User
from ai_company.main import create_app

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="需要已迁移的隔离 PostgreSQL 测试库"),
]
FOUNDER = {
    "email": "a4-founder@example.com",
    "display_name": "A4认证创始人",
    "password": "A4FounderPass123!",
}
MEMBER = {
    "email": "a4-member@example.com",
    "display_name": "A4认证成员",
    "password": "A4MemberPass123!",
}
MEMBER_TWO = {
    "email": "a4-member2@example.com",
    "display_name": "A4认证第二成员",
    "password": "A4MemberTwo123!",
}
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="a4-auth-permission-jwt-secret-" + "q" * 36,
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
def clean_database(api_engine: Engine) -> Iterator[None]:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    statement = f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"
    with api_engine.begin() as connection:
        connection.execute(text(statement))
    try:
        yield
    finally:
        with api_engine.begin() as connection:
            connection.execute(text(statement))


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _bootstrap(client: TestClient) -> tuple[dict, dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    return response.json(), _login(client, FOUNDER["email"], FOUNDER["password"])


def _create_user(
    client: TestClient, founder_headers: dict[str, str], body: dict, role: str = "member"
) -> tuple[dict, dict[str, str]]:
    response = client.post(f"{API}/users", headers=founder_headers, json={**body, "role": role})
    assert response.status_code == 201, response.text
    return response.json(), _login(client, body["email"], body["password"])


def _throttle_key(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def test_login_failure_lockout_unknown_same_and_recovery(
    client: TestClient, api_engine: Engine
) -> None:
    _, founder_headers = _bootstrap(client)
    _create_user(client, founder_headers, MEMBER)

    # Five wrong passwords produce 401 and set a 15-minute lock.
    for _ in range(5):
        response = client.post(
            f"{API}/auth/login", json={"email": MEMBER["email"], "password": "wrong-pass"}
        )
        assert response.status_code == 401
    with Session(api_engine) as db:
        row = db.scalar(
            select(AuthLoginThrottle).where(
                AuthLoginThrottle.email_key == _throttle_key(MEMBER["email"])
            )
        )
        assert row is not None
        assert row.failed_attempts == 5
        assert row.locked_until is not None
        locked_until = row.locked_until

    # Correct password during the lock is also rejected, with Retry-After.
    response = client.post(
        f"{API}/auth/login", json={"email": MEMBER["email"], "password": MEMBER["password"]}
    )
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1
    with Session(api_engine) as db:
        again = db.scalar(
            select(AuthLoginThrottle).where(
                AuthLoginThrottle.email_key == _throttle_key(MEMBER["email"])
            )
        )
        assert again is not None and again.locked_until == locked_until

    # Simulate expiry in the test DB; the next valid login succeeds and clears state.
    with Session(api_engine) as db:
        expired = db.scalar(
            select(AuthLoginThrottle).where(
                AuthLoginThrottle.email_key == _throttle_key(MEMBER["email"])
            )
        )
        assert expired is not None
        expired.locked_until = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    _login(client, MEMBER["email"], MEMBER["password"])
    with Session(api_engine) as db:
        cleared = db.scalar(
            select(AuthLoginThrottle).where(
                AuthLoginThrottle.email_key == _throttle_key(MEMBER["email"])
            )
        )
        assert cleared is not None
        assert cleared.failed_attempts == 0 and cleared.locked_until is None

    # Unknown email follows the same throttle and status behavior (no enumeration).
    unknown = "does-not-exist@example.com"
    for _ in range(5):
        response = client.post(
            f"{API}/auth/login", json={"email": unknown, "password": "wrong-pass"}
        )
        assert response.status_code == 401
    response = client.post(f"{API}/auth/login", json={"email": unknown, "password": "wrong-pass"})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


def test_role_change_immediate_and_deactivation_invalidates_old_token(
    client: TestClient,
) -> None:
    founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_user(client, founder_headers, MEMBER)

    assert client.get(f"{API}/tools/grants", headers=member_headers).status_code == 403
    promoted = client.patch(
        f"{API}/users/{member['id']}", headers=founder_headers, json={"role": "admin"}
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"
    # Old token is immediately treated as the DB role, proving the JWT claim is not trusted.
    assert client.get(f"{API}/tools/grants", headers=member_headers).status_code == 200

    demoted = client.patch(
        f"{API}/users/{member['id']}", headers=founder_headers, json={"role": "member"}
    )
    assert demoted.status_code == 200
    assert client.get(f"{API}/tools/grants", headers=member_headers).status_code == 403

    deactivated = client.patch(
        f"{API}/users/{member['id']}", headers=founder_headers, json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False
    assert client.get(f"{API}/auth/me", headers=member_headers).status_code == 401

    self_deactivation = client.patch(
        f"{API}/users/{founder['id']}", headers=founder_headers, json={"is_active": False}
    )
    assert self_deactivation.status_code == 409
    self_demotion = client.patch(
        f"{API}/users/{founder['id']}", headers=founder_headers, json={"role": "member"}
    )
    assert self_demotion.status_code == 409


def test_admin_cannot_promote_or_use_founder_only_user_update(client: TestClient) -> None:
    _, founder_headers = _bootstrap(client)
    _admin, admin_headers = _create_user(client, founder_headers, MEMBER, role="admin")
    _member, member_headers = _create_user(client, founder_headers, MEMBER_TWO, role="member")

    create_founder = client.post(
        f"{API}/users", headers=admin_headers, json={**MEMBER_TWO, "role": "founder"}
    )
    assert create_founder.status_code == 403
    patch_role = client.patch(
        f"{API}/users/{_member['id']}", headers=admin_headers, json={"role": "admin"}
    )
    assert patch_role.status_code == 403
    self_promote = client.patch(
        f"{API}/users/{_admin['id']}", headers=admin_headers, json={"role": "founder"}
    )
    assert self_promote.status_code == 403
    # Existing normal-user token remains usable (no route unexpectedly broke).
    assert client.get(f"{API}/auth/me", headers=member_headers).status_code == 200


def test_two_founders_cannot_concurrently_demote_each_other(
    client: TestClient, api_settings: Settings, api_engine: Engine
) -> None:
    founder, founder_headers = _bootstrap(client)
    second, _ = _create_user(client, founder_headers, MEMBER, role="founder")
    second_headers = _login(client, MEMBER["email"], MEMBER["password"])
    barrier = threading.Barrier(2)

    def worker(target_id: str, headers: dict[str, str]) -> tuple[int, str]:
        with TestClient(create_app(api_settings)) as local_client:
            barrier.wait(timeout=30)
            result = local_client.patch(
                f"{API}/users/{target_id}", headers=headers, json={"is_active": False}
            )
            return result.status_code, result.text

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda args: worker(*args),
                [(second["id"], founder_headers), (founder["id"], second_headers)],
            )
        )
    statuses = sorted(status for status, _ in results)
    assert statuses == [200, 409], results
    with Session(api_engine) as db:
        active = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "founder", User.is_active.is_(True))
        )
        assert active == 1


def test_create_task_rejects_foreign_parent_and_project(
    client: TestClient, api_engine: Engine
) -> None:
    _, founder_headers = _bootstrap(client)
    member_one, one_headers = _create_user(client, founder_headers, MEMBER)
    member_two, two_headers = _create_user(client, founder_headers, MEMBER_TWO)

    with Session(api_engine) as db:
        foreign_project = Project(name="A4归属测试项目", owner_id=UUID(member_one["id"]))
        db.add(foreign_project)
        db.commit()
        project_id = str(foreign_project.id)

    base = {
        "title": "A4归属测试任务",
        "description": "仅用于权限校验",
        "priority": 2,
        "input_data": {"owner": "member-one"},
    }
    own = client.post(f"{API}/tasks", headers=one_headers, json={**base, "project_id": project_id})
    assert own.status_code == 201, own.text
    own_task = own.json()

    cross_parent = client.post(
        f"{API}/tasks",
        headers=two_headers,
        json={**base, "parent_task_id": own_task["id"]},
    )
    assert cross_parent.status_code == 403
    cross_project = client.post(
        f"{API}/tasks",
        headers=two_headers,
        json={**base, "project_id": project_id},
    )
    assert cross_project.status_code == 403

    own_two = client.post(f"{API}/tasks", headers=two_headers, json=base)
    assert own_two.status_code == 201
    patch_parent = client.patch(
        f"{API}/tasks/{own_two.json()['id']}",
        headers=two_headers,
        json={"parent_task_id": own_task["id"]},
    )
    assert patch_parent.status_code == 403
    patch_project = client.patch(
        f"{API}/tasks/{own_two.json()['id']}",
        headers=two_headers,
        json={"project_id": project_id},
    )
    assert patch_project.status_code == 403
