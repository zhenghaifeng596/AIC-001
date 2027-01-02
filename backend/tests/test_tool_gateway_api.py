from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.models import Agent, ToolExecution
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
    "email": "tool-founder@example.com",
    "display_name": "工具网关测试创始人",
    "password": "ToolFounderPass123!",
}
MEMBER = {
    "email": "tool-member@example.com",
    "display_name": "工具网关测试成员",
    "password": "ToolMemberPass123!",
}
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))


@pytest.fixture(scope="module")
def workspace(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("tool-gateway") / "workspace"
    path.mkdir(parents=True)
    return path


@pytest.fixture(scope="module")
def api_settings(workspace: Path) -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="tool-gateway-test-jwt-secret-" + "t" * 40,
        access_token_expire_minutes=60,
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
        tool_workspace_root=str(workspace),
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


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def _reset_workspace(root: Path) -> None:
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.name", "AI-Company Tool Test")
    _git(root, "config", "user.email", "tool-test@example.com")
    _git(root, "config", "commit.gpgsign", "false")
    (root / "README.md").write_text("initial\n", encoding="utf-8")
    _git(root, "add", "--", "README.md")
    _git(root, "commit", "-q", "-m", "initial")
    _git(root, "checkout", "-q", "-b", "feature/tool-gateway")


@pytest.fixture(autouse=True)
def clean_state(api_engine: Engine, workspace: Path) -> Iterator[None]:
    _truncate_all(api_engine)
    _reset_workspace(workspace)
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
    response = client.post(f"{API}/users", headers=admin_headers, json=MEMBER)
    assert response.status_code == 201, response.text
    return response.json(), _login(client, MEMBER["email"], MEMBER["password"])


def _create_agent(
    client: TestClient,
    headers: dict[str, str],
    *,
    slug: str = "tool-gateway-test-agent",
    name: str = "工具网关测试智能体",
) -> dict[str, object]:
    response = client.post(
        f"{API}/agents",
        headers=headers,
        json={
            "name": name,
            "slug": slug,
            "description": "仅用于 V3 工具权限网关集成测试",
            "agent_type": "specialist",
            "settings": {"tool_gateway_test": True},
            "max_calls_per_task": 30,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_task(
    client: TestClient,
    headers: dict[str, str],
    *,
    agent_id: str | None,
    task_status: str = "assigned",
) -> dict[str, object]:
    response = client.post(
        f"{API}/tasks",
        headers=headers,
        json={
            "title": "工具网关测试任务",
            "description": "用于验证工具权限与审计",
            "priority": 2,
            "input_data": {"test": "tool-gateway"},
        },
    )
    assert response.status_code == 201, response.text
    task = response.json()
    update: dict[str, object] = {"status": task_status}
    if agent_id is not None:
        update["assigned_agent_id"] = agent_id
    changed = client.patch(f"{API}/tasks/{task['id']}", headers=headers, json=update)
    assert changed.status_code == 200, changed.text
    return changed.json()


def _put_grant(
    client: TestClient,
    headers: dict[str, str],
    agent_id: str,
    tool_name: str,
    *,
    allowed_paths: list[str] | None = None,
    allowed_branch_prefixes: list[str] | None = None,
    max_timeout_seconds: float = 30,
    max_calls_per_task: int = 20,
    max_read_bytes: int = 20_000,
    description: str = "工具网关测试授权",
) -> dict[str, object]:
    permissions = {
        "version": 1,
        "allowed_paths": allowed_paths or [],
        "allowed_branch_prefixes": allowed_branch_prefixes or [],
        "max_timeout_seconds": max_timeout_seconds,
        "max_calls_per_task": max_calls_per_task,
        "max_read_bytes": max_read_bytes,
    }
    response = client.put(
        f"{API}/tools/grants/{agent_id}/{tool_name}",
        headers=headers,
        json={"description": description, "permissions": permissions, "is_enabled": True},
    )
    assert response.status_code in {200, 201}, response.text
    return response.json()


def _execute(
    client: TestClient,
    headers: dict[str, str],
    *,
    task_id: str,
    agent_id: str,
    tool_name: str,
    arguments: dict[str, object] | None = None,
):
    return client.post(
        f"{API}/tools/execute",
        headers=headers,
        json={
            "task_id": task_id,
            "agent_id": agent_id,
            "tool_name": tool_name,
            "arguments": arguments or {},
        },
    )


def _audit_rows(api_engine: Engine) -> list[ToolExecution]:
    with Session(api_engine) as db:
        return list(db.scalars(select(ToolExecution).order_by(ToolExecution.id)).all())


def test_catalog_and_grant_management_are_admin_gated(client: TestClient) -> None:
    assert client.get(f"{API}/tools/catalog").status_code == 401
    founder, headers = _bootstrap(client)
    # This value is only used to exercise the API contract; no real credential exists.
    del founder
    agent = _create_agent(client, headers)
    catalog = client.get(f"{API}/tools/catalog", headers=headers)
    assert catalog.status_code == 200
    names = {item["name"] for item in catalog.json()["tools"]}
    assert names == {
        "repo.read",
        "repo.write",
        "tests.run",
        "git.status",
        "git.diff",
        "git.current_branch",
        "git.create_branch",
        "git.stage",
        "git.commit",
    }
    assert all(item["description"] for item in catalog.json()["tools"])

    _member, member_headers = _create_member(client, headers)
    assert client.get(f"{API}/tools/grants", headers=member_headers).status_code == 403

    invalid_tool = client.put(
        f"{API}/tools/grants/{agent['id']}/shell.exec",
        headers=headers,
        json={"permissions": {"allowed_paths": []}},
    )
    assert invalid_tool.status_code == 404
    missing_paths = client.put(
        f"{API}/tools/grants/{agent['id']}/repo.read",
        headers=headers,
        json={"permissions": {"allowed_paths": []}},
    )
    assert missing_paths.status_code == 422
    missing_branch = client.put(
        f"{API}/tools/grants/{agent['id']}/repo.write",
        headers=headers,
        json={"permissions": {"allowed_paths": ["src"]}},
    )
    assert missing_branch.status_code == 422
    traversal = client.put(
        f"{API}/tools/grants/{agent['id']}/repo.read",
        headers=headers,
        json={"permissions": {"allowed_paths": ["../src"]}},
    )
    assert traversal.status_code == 422

    first = client.put(
        f"{API}/tools/grants/{agent['id']}/repo.read",
        headers=headers,
        json={
            "description": "只读 src",
            "permissions": {"allowed_paths": ["src"], "max_read_bytes": 2000},
            "is_enabled": True,
        },
    )
    assert first.status_code == 201, first.text
    grant = first.json()
    assert grant["tool_name"] == "repo.read"
    assert grant["permissions"]["allowed_paths"] == ["src"]
    assert grant["is_enabled"] is True

    second = client.put(
        f"{API}/tools/grants/{agent['id']}/repo.read",
        headers=headers,
        json={
            "description": "只读 src 更新",
            "permissions": {"allowed_paths": ["src"], "max_read_bytes": 3000},
            "is_enabled": True,
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["id"] == grant["id"]
    assert second.json()["permissions"]["max_read_bytes"] == 3000

    listed = client.get(f"{API}/tools/grants", headers=headers).json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == grant["id"]


def test_execute_is_disabled_without_explicit_tool_workspace(
    client: TestClient, api_settings: Settings
) -> None:
    _, headers = _bootstrap(client)
    agent = _create_agent(client, headers)
    task = _create_task(client, headers, agent_id=str(agent["id"]))
    disabled_settings = api_settings.model_copy(update={"tool_workspace_root": None})
    with TestClient(create_app(disabled_settings)) as disabled_client:
        response = disabled_client.post(
            f"{API}/tools/execute",
            headers=headers,
            json={
                "task_id": task["id"],
                "agent_id": agent["id"],
                "tool_name": "repo.read",
                "arguments": {"path": "src/example.txt"},
            },
        )
    assert response.status_code == 503
    assert "工具工作区" in response.json()["detail"]


def test_execution_denials_are_persisted(client: TestClient, api_engine: Engine) -> None:
    _founder, headers = _bootstrap(client)
    agent = _create_agent(client, headers)
    task = _create_task(client, headers, agent_id=str(agent["id"]), task_status="assigned")

    no_grant = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert no_grant.status_code == 403
    assert no_grant.json()["detail"]["code"] == "tool_not_granted"

    _put_grant(client, headers, str(agent["id"]), "repo.read", allowed_paths=["src"])
    invalid_arguments = _execute(
        client, headers, task_id=str(task["id"]), agent_id=str(agent["id"]), tool_name="repo.read"
    )
    assert invalid_arguments.status_code == 403
    assert invalid_arguments.json()["detail"]["code"] == "invalid_arguments"

    pending_task = _create_task(client, headers, agent_id=str(agent["id"]), task_status="pending")
    wrong_state = _execute(
        client,
        headers,
        task_id=str(pending_task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert wrong_state.status_code == 403
    assert wrong_state.json()["detail"]["code"] == "task_not_executable"

    unassigned_task = _create_task(client, headers, agent_id=None, task_status="assigned")
    not_assigned = _execute(
        client,
        headers,
        task_id=str(unassigned_task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert not_assigned.status_code == 403
    assert not_assigned.json()["detail"]["code"] == "agent_not_assigned"

    _member, member_headers = _create_member(client, headers)
    wrong_user = _execute(
        client,
        member_headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert wrong_user.status_code == 403
    assert wrong_user.json()["detail"]["code"] == "task_access_denied"

    unknown_agent = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(uuid4()),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert unknown_agent.status_code == 403
    assert unknown_agent.json()["detail"]["code"] == "agent_not_found"

    with Session(api_engine) as db:
        row = db.get(Agent, UUID(str(agent["id"])))
        assert row is not None
        row.is_active = False
        db.commit()
    inactive = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/example.txt"},
    )
    assert inactive.status_code == 403
    assert inactive.json()["detail"]["code"] == "agent_inactive"

    rows = _audit_rows(api_engine)
    assert len(rows) == 7
    assert all(row.permission_decision == "denied" for row in rows)
    assert {
        "tool_not_granted",
        "invalid_arguments",
        "task_not_executable",
        "agent_not_assigned",
        "task_access_denied",
        "agent_not_found",
        "agent_inactive",
    } == {row.error_code for row in rows}


def test_read_paths_symlinks_and_sensitive_files_are_enforced(
    client: TestClient, api_engine: Engine, workspace: Path
) -> None:
    _, headers = _bootstrap(client)
    agent = _create_agent(client, headers)
    task = _create_task(client, headers, agent_id=str(agent["id"]))
    _put_grant(
        client, headers, str(agent["id"]), "repo.read", allowed_paths=["src"], max_read_bytes=10_000
    )
    (workspace / "src").mkdir()
    (workspace / "docs").mkdir()
    (workspace / "src" / "allowed.txt").write_text("hello", encoding="utf-8")
    (workspace / "docs" / "not_allowed.txt").write_text("no", encoding="utf-8")
    (workspace / ".env").write_text("FAKE_SECRET=value", encoding="utf-8")
    (workspace / "src" / "secret.pem").write_text("fake key", encoding="utf-8")
    os.symlink(workspace / ".env", workspace / "src" / "linked-secret.txt")

    allowed = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.read",
        arguments={"path": "src/allowed.txt"},
    )
    assert allowed.status_code == 200, allowed.text
    body = allowed.json()
    assert body["success"] is True
    assert body["permission_decision"] == "allowed"
    assert body["result_summary"]["content"] == "hello"

    denied = [
        ("docs/not_allowed.txt", "path_not_allowed"),
        ("src/../docs/not_allowed.txt", "path_not_allowed"),
        (".env", "sensitive_path"),
        ("src/secret.pem", "sensitive_path"),
        ("src/linked-secret.txt", "sensitive_path"),
        ("../../etc/passwd", "workspace_path_denied"),
    ]
    for path, code in denied:
        response = _execute(
            client,
            headers,
            task_id=str(task["id"]),
            agent_id=str(agent["id"]),
            tool_name="repo.read",
            arguments={"path": path},
        )
        assert response.status_code == 403, (path, response.text)
        assert response.json()["detail"]["code"] == code, path

    rows = _audit_rows(api_engine)
    assert len(rows) == 1 + len(denied)
    assert sum(row.permission_decision == "allowed" for row in rows) == 1
    assert all(
        row.permission_decision == "denied"
        for row in rows
        if row.tool_name == "repo.read" and row.error_code is not None
    )


def test_repo_write_and_git_operations_need_allowed_branch(
    client: TestClient, api_engine: Engine, workspace: Path
) -> None:
    _, headers = _bootstrap(client)
    agent = _create_agent(client, headers)
    task = _create_task(client, headers, agent_id=str(agent["id"]))
    for tool in (
        "repo.write",
        "git.status",
        "git.diff",
        "git.stage",
        "git.commit",
        "git.current_branch",
    ):
        _put_grant(
            client,
            headers,
            str(agent["id"]),
            tool,
            allowed_paths=["src"],
            allowed_branch_prefixes=["feature/"],
        )
    _put_grant(
        client,
        headers,
        str(agent["id"]),
        "git.create_branch",
        allowed_branch_prefixes=["feature/"],
    )

    written = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.write",
        arguments={"path": "src/generated.py", "content": "VALUE = 1\n"},
    )
    assert written.status_code == 200, written.text
    assert written.json()["success"] is True
    assert (workspace / "src" / "generated.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    written_id = UUID(written.json()["id"])
    with Session(api_engine) as db:
        written_audit = db.get(ToolExecution, written_id)
        assert written_audit is not None
        assert "content" not in written_audit.arguments_summary
        assert written_audit.arguments_summary["content_chars"] == len("VALUE = 1\n")

    outside = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.write",
        arguments={"path": "docs/outside.py", "content": "VALUE = 2\n"},
    )
    assert outside.status_code == 403
    assert outside.json()["detail"]["code"] == "path_not_allowed"

    _git(workspace, "checkout", "-q", "main")
    wrong_branch = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="repo.write",
        arguments={"path": "src/blocked.py", "content": "VALUE = 2\n"},
    )
    assert wrong_branch.status_code == 403
    assert wrong_branch.json()["detail"]["code"] == "branch_not_allowed"
    _git(workspace, "checkout", "-q", "feature/tool-gateway")

    status_response = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.status",
        arguments={},
    )
    assert status_response.status_code == 200, status_response.text
    assert "src/" in status_response.json()["result_summary"]["stdout"]
    diff_response = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.diff",
        arguments={},
    )
    assert diff_response.status_code == 200

    for tool_name, arguments in (
        ("git.stage", {"path": "src/generated.py"}),
        ("git.commit", {"message": "Add generated file"}),
    ):
        response = _execute(
            client,
            headers,
            task_id=str(task["id"]),
            agent_id=str(agent["id"]),
            tool_name=tool_name,
            arguments=arguments,
        )
        assert response.status_code == 200, (tool_name, response.text)
        assert response.json()["success"] is True
    assert _git(workspace, "log", "-1", "--pretty=%s").stdout.strip() == "Add generated file"

    branch_before = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.current_branch",
        arguments={},
    )
    assert branch_before.json()["result_summary"]["stdout"].strip() == "feature/tool-gateway"
    created = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.create_branch",
        arguments={"name": "feature/next"},
    )
    assert created.status_code == 200, created.text
    branch_after = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.current_branch",
        arguments={},
    )
    assert branch_after.json()["result_summary"]["stdout"].strip() == "feature/next"

    bad_branch = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.create_branch",
        arguments={"name": "hotfix/not-allowed"},
    )
    assert bad_branch.status_code == 403
    assert bad_branch.json()["detail"]["code"] == "branch_not_allowed"

    (workspace / "src" / ".env").write_text("FAKE_SECRET=value", encoding="utf-8")
    staged_secret = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="git.stage",
        arguments={"path": "src/.env"},
    )
    assert staged_secret.status_code == 403
    assert staged_secret.json()["detail"]["code"] == "sensitive_path"


def test_tests_run_real_subprocess_and_enforces_call_limit(
    client: TestClient, api_engine: Engine, workspace: Path
) -> None:
    _, headers = _bootstrap(client)
    agent = _create_agent(client, headers)
    task = _create_task(client, headers, agent_id=str(agent["id"]))
    _put_grant(
        client,
        headers,
        str(agent["id"]),
        "tests.run",
        allowed_paths=["tests"],
        max_timeout_seconds=10,
        max_calls_per_task=1,
    )
    tests_dir = workspace / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_ok.py").write_text(
        "def test_ok():\n    assert 2 + 2 == 4\n", encoding="utf-8"
    )
    first = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="tests.run",
        arguments={"paths": ["tests/test_ok.py"], "timeout_seconds": 5},
    )
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["success"] is True
    assert result["exit_code"] == 0
    assert "1 passed" in result["result_summary"]["stdout"]
    assert result["duration_ms"] is not None

    second = _execute(
        client,
        headers,
        task_id=str(task["id"]),
        agent_id=str(agent["id"]),
        tool_name="tests.run",
        arguments={"paths": ["tests/test_ok.py"], "timeout_seconds": 5},
    )
    assert second.status_code == 403
    assert second.json()["detail"]["code"] == "tool_call_limit_reached"
    rows = _audit_rows(api_engine)
    assert sorted((row.permission_decision, row.success) for row in rows) == [
        ("allowed", True),
        ("denied", False),
    ]


def test_execution_audit_visibility_and_filters(client: TestClient, api_engine: Engine) -> None:
    _founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_member(client, founder_headers)
    agent = _create_agent(client, founder_headers)
    _put_grant(client, founder_headers, str(agent["id"]), "git.current_branch")
    founder_task = _create_task(client, founder_headers, agent_id=str(agent["id"]))
    member_task = _create_task(client, member_headers, agent_id=None, task_status="pending")
    assigned_member_task = client.patch(
        f"{API}/tasks/{member_task['id']}",
        headers=founder_headers,
        json={"assigned_agent_id": agent["id"], "status": "assigned"},
    )
    assert assigned_member_task.status_code == 200, assigned_member_task.text

    assert (
        _execute(
            client,
            founder_headers,
            task_id=str(founder_task["id"]),
            agent_id=str(agent["id"]),
            tool_name="git.current_branch",
        ).status_code
        == 200
    )
    assert (
        _execute(
            client,
            member_headers,
            task_id=str(member_task["id"]),
            agent_id=str(agent["id"]),
            tool_name="git.current_branch",
        ).status_code
        == 200
    )

    all_rows = client.get(f"{API}/tools/executions?limit=100", headers=founder_headers)
    assert all_rows.status_code == 200
    assert all_rows.json()["total"] == 2
    member_rows = client.get(f"{API}/tools/executions", headers=member_headers)
    assert member_rows.status_code == 200
    assert member_rows.json()["total"] == 1
    assert member_rows.json()["items"][0]["requested_by_user_id"] == member["id"]
    filtered = client.get(
        f"{API}/tools/executions",
        headers=founder_headers,
        params={
            "task_id": founder_task["id"],
            "decision": "allowed",
            "tool_name": "git.current_branch",
        },
    )
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["task_id"] == founder_task["id"]
    with Session(api_engine) as db:
        assert db.scalar(select(func.count()).select_from(ToolExecution)) == 2
