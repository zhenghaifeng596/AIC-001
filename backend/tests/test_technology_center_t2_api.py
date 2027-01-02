from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import t2_test_support as support
import test_manager_api as tm
import test_specialists_api as ts
from ai_company.db.models import (
    Agent,
    AgentTool,
    Approval,
    Department,
    ModelUsage,
    Output,
    Task,
    TaskLog,
    ToolExecution,
)

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL or not support.sandbox_env_configured(),
        reason="需要隔离 PostgreSQL 测试库及 T2 沙箱镜像环境变量",
    ),
]


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    with api_engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {', '.join(tm.DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
        )
    try:
        yield
    finally:
        with api_engine.begin() as connection:
            connection.execute(
                text(f"TRUNCATE TABLE {', '.join(tm.DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
            )


@pytest.fixture
def workspace_base() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="aic001-t2-fake-", dir="/tmp"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _plan_and_prepare(
    client,
    headers,
    engine: Engine,
    base: Path,
    *,
    branch: str = "t2/feature",
    software_tools: tuple[str, ...] | None = None,
):
    root = support.create_task(client, headers)
    answer = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
    assert answer.status_code == 200, answer.text
    children = answer.json()["subtasks"]
    support.prepare_workspace(base, root["id"], branch=branch)
    support.grant_t2_tools(client, headers, engine, software_tools=software_tools)
    support.set_child_budgets(client, headers, children)
    return root, children


def test_t2_service_bound_chain_uses_real_tools_sandbox_and_independent_qa(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "implement approved function",
            )
        ),
        tm._result(
            support.tool_action(
                "tests.run",
                {"paths": ["test_math_utils.py"], "timeout_seconds": 30},
                "run real tests",
            )
        ),
        tm._result(
            {
                "action": "final",
                "result": support.implementation_final_result(),
            }
        ),
        tm._result(
            support.tool_action(
                "tests.run",
                {"paths": ["test_math_utils.py"], "timeout_seconds": 30},
                "independent QA test run",
            )
        ),
        tm._result(
            {
                "action": "final",
                "result": support.qa_final_result("pass"),
            }
        ),
        tm._result(ts.SUMMARY_PAYLOAD),
        tm._result(ts.QUALITY_PASS),
    ]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root, children = _plan_and_prepare(client, headers, api_engine, workspace_base)
        implementation = support.child_by_service(children, "TC-SVC-03")
        qa = support.child_by_service(children, "TC-SVC-04")
        assert implementation["input_data"]["technology_service"]["executor_specialist_slug"] == (
            "tech-software-engineer"
        )
        assert qa["input_data"]["technology_service"]["executor_specialist_slug"] == (
            "tech-qa-engineer"
        )

        impl_response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert impl_response.status_code == 200, impl_response.text
        impl_body = impl_response.json()
        assert impl_body["task"]["status"] == "completed"
        assert impl_body["output"]["output_type"] == "technology_implementation_result"
        assert impl_body["result"]["tests"][0]["outcome"] == "passed"

        qa_response = client.post(
            f"{tm.API}/specialists/tasks/{qa['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-qa-engineer"},
        )
        assert qa_response.status_code == 200, qa_response.text
        qa_body = qa_response.json()
        assert qa_body["task"]["status"] == "completed"
        assert qa_body["output"]["output_type"] == "technology_qa_result"
        assert qa_body["result"]["verdict"] == "pass"
        assert "已实现 math_utils.add" in provider.requests[4].messages[1].content

        summary = client.post(f"{tm.API}/manager/tasks/{root['id']}/summarize", headers=headers)
        assert summary.status_code == 200, summary.text
        quality = client.post(f"{tm.API}/quality/tasks/{root['id']}/review", headers=headers)
        assert quality.status_code == 200, quality.text
        assert quality.json()["task"]["status"] == "awaiting_approval"
        assert len(provider.requests) == 8

        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Agent)) == 13
            department = session.scalar(
                select(Department).where(Department.code == "technology_automation")
            )
            assert department is not None
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Agent)
                    .where(Agent.department_id == department.id)
                )
                == 5
            )
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(AgentTool)
                    .where(AgentTool.is_enabled.is_(True))
                )
                > 0
            )
            assert session.scalar(select(func.count()).select_from(Approval)) == 0
            assert session.scalar(select(func.count()).select_from(Output)) == 2
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 8
            test_executions = list(
                session.scalars(
                    select(ToolExecution).where(ToolExecution.tool_name == "tests.run")
                ).all()
            )
            assert len(test_executions) == 2
            assert all(row.permission_decision == "allowed" for row in test_executions)
            assert all(row.success is True for row in test_executions)
            assert all(
                row.result_summary["sandbox"]["network_mode"] == "none"
                and row.result_summary["sandbox"]["read_only_root"] is True
                and row.result_summary["sandbox"]["workspace_read_only"] is True
                and row.result_summary["sandbox"]["container_removed"] is True
                for row in test_executions
            )
            root_db = session.get(Task, UUID(root["id"]))
            assert root_db is not None and root_db.status.value == "awaiting_approval"
            impl_db = session.get(Task, UUID(implementation["id"]))
            assert impl_db is not None and impl_db.status.value == "completed"
            assert impl_db.extra_data["t2_tool_loop"]["status"] == "completed"
            assert impl_db.extra_data["t2_tool_loop"]["last_test_passed"] is True
            assert impl_db.extra_data["t2_tool_loop"]["written_paths"] == ["math_utils.py"]
            qa_db = session.get(Task, UUID(qa["id"]))
            assert qa_db is not None and qa_db.status.value == "completed"
            assert qa_db.extra_data["t2_tool_loop"]["qa_verdict"] == "pass"
            events = set(
                session.scalars(
                    select(TaskLog.event_type).where(
                        TaskLog.task_id.in_([UUID(implementation["id"]), UUID(qa["id"])])
                    )
                ).all()
            )
            assert "t2.tool_loop_started" in events
            assert "t2.tool_result" in events
            assert "t2.tool_loop_completed" in events
            assert "specialist.run_completed" in events


def test_t2_role_direct_tool_execution_requires_controlled_loop(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [tm._result(support.T2_PLAN_PAYLOAD)]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        _, children = _plan_and_prepare(client, headers, api_engine, workspace_base)
        implementation = support.child_by_service(children, "TC-SVC-03")
        agent_id = support.agent_ids(api_engine)["tech-software-engineer"]
        # Direct execution is only meaningful once the T2 role owns the task;
        # the controlled loop performs this assignment itself.
        with Session(api_engine) as session:
            task_row = session.get(Task, UUID(implementation["id"]))
            assert task_row is not None
            task_row.assigned_agent_id = UUID(agent_id)
            session.commit()
        response = client.post(
            f"{tm.API}/tools/execute",
            headers=headers,
            json={
                "task_id": implementation["id"],
                "agent_id": agent_id,
                "tool_name": "repo.write",
                "arguments": {"path": "math_utils.py", "content": "x = 1\n"},
            },
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "t2_loop_required"
        assert len(provider.requests) == 1
        with Session(api_engine) as session:
            denied = session.scalar(
                select(ToolExecution).where(
                    ToolExecution.task_id == UUID(implementation["id"]),
                    ToolExecution.tool_name == "repo.write",
                )
            )
            assert denied is not None
            assert denied.permission_decision == "denied"
            assert denied.error_code == "t2_loop_required"
            assert denied.success is False


def test_t2_qa_role_cannot_write_code_or_self_approve(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "attempt QA write",
            )
        ),
    ]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root, children = _plan_and_prepare(client, headers, api_engine, workspace_base)
        qa = support.child_by_service(children, "TC-SVC-04")
        response = client.post(
            f"{tm.API}/specialists/tasks/{qa['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-qa-engineer"},
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "t2_tool_permission_denied"
        assert len(provider.requests) == 2
        workspace = workspace_base / root["id"]
        assert "NotImplementedError" in (workspace / "math_utils.py").read_text(encoding="utf-8")
        with Session(api_engine) as session:
            failed = session.get(Task, UUID(qa["id"]))
            assert failed is not None and failed.status.value == "failed"
            denied = session.scalar(
                select(ToolExecution).where(
                    ToolExecution.task_id == UUID(qa["id"]),
                    ToolExecution.tool_name == "repo.write",
                )
            )
            assert denied is not None
            assert denied.permission_decision == "denied"
            assert denied.error_code == "t2_role_tool_not_allowed"
            assert denied.success is False
            assert session.scalar(select(func.count()).select_from(Output)) == 0


def test_t2_model_call_limit_stops_and_records_failure(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "first write then limit",
            )
        ),
    ]
    overrides = support.t2_settings_overrides(
        workspace_base, t2_tool_loop_max_model_calls_per_task=1
    )
    with tm._client(results, **overrides) as (client, provider):
        _, headers = tm._bootstrap(client)
        _, children = _plan_and_prepare(client, headers, api_engine, workspace_base)
        implementation = support.child_by_service(children, "TC-SVC-03")
        response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "t2_loop_limit_reached"
        assert len(provider.requests) == 2
        with Session(api_engine) as session:
            failed = session.get(Task, UUID(implementation["id"]))
            assert failed is not None and failed.status.value == "failed"
            assert failed.extra_data["t2_tool_loop"]["status"] == "failed"
            events = set(
                session.scalars(
                    select(TaskLog.event_type).where(TaskLog.task_id == UUID(implementation["id"]))
                ).all()
            )
            assert "t2.tool_loop_failed" in events
            assert session.scalar(select(func.count()).select_from(Output)) == 0


def test_t2_loop_refuses_write_to_main_without_granting_branch_escape(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    software_tools = tuple(
        name
        for name in support.T2_TOOL_NAMES_BY_ROLE["tech-software-engineer"]
        if name != "git.create_branch"
    )
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "attempt write on current main branch",
            )
        ),
    ]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root, children = _plan_and_prepare(
            client,
            headers,
            api_engine,
            workspace_base,
            branch="main",
            software_tools=software_tools,
        )
        implementation = support.child_by_service(children, "TC-SVC-03")
        response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "t2_tool_permission_denied"
        assert len(provider.requests) == 2
        workspace = workspace_base / root["id"]
        assert "NotImplementedError" in (workspace / "math_utils.py").read_text(encoding="utf-8")
        with Session(api_engine) as session:
            failed = session.get(Task, UUID(implementation["id"]))
            assert failed is not None and failed.status.value == "failed"
            assert failed.last_error
            denied = session.scalar(
                select(ToolExecution).where(
                    ToolExecution.task_id == UUID(implementation["id"]),
                    ToolExecution.tool_name == "repo.write",
                )
            )
            assert denied is not None
            assert denied.permission_decision == "denied"
            assert denied.error_code == "branch_not_allowed"
            assert denied.success is False
            assert session.scalar(select(func.count()).select_from(Output)) == 0


def test_t2_loop_requires_explicit_grants_and_exposes_only_granted_tools(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "repo.read", {"path": "math_utils.py"}, "read current implementation"
            )
        ),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "implement approved function",
            )
        ),
        tm._result(
            support.tool_action(
                "tests.run", {"paths": ["test_math_utils.py"], "timeout_seconds": 30}, "run tests"
            )
        ),
        tm._result({"action": "final", "result": support.implementation_final_result()}),
    ]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = support.create_task(client, headers)
        plan = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert plan.status_code == 200, plan.text
        children = plan.json()["subtasks"]
        support.prepare_workspace(workspace_base, root["id"])
        implementation = support.child_by_service(children, "TC-SVC-03")
        support.set_child_budgets(client, headers, [implementation])

        denied = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert denied.status_code == 409, denied.text
        assert denied.json()["detail"]["code"] == "t2_tool_loop_disabled"
        assert len(provider.requests) == 1

        support.grant_t2_tools(
            client,
            headers,
            api_engine,
            software_tools=("repo.read", "repo.write", "tests.run"),
            qa_tools=("repo.read", "tests.run"),
        )
        completed = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert completed.status_code == 200, completed.text
        prompt = provider.requests[1].messages[0].content
        marker = "允许的工具（名称、描述、参数 schema）："
        start = prompt.index(marker) + len(marker)
        end = prompt.index("\nfinal 的 result", start)
        exposed = {item["tool_name"] for item in json.loads(prompt[start:end])}
        assert exposed == {"repo.read", "repo.write", "tests.run"}


def test_t2_tool_call_limit_stops_before_second_tool_execution(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(support.tool_action("repo.read", {"path": "math_utils.py"}, "first tool")),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "second tool must not execute",
            )
        ),
    ]
    overrides = support.t2_settings_overrides(
        workspace_base, t2_tool_loop_max_tool_calls_per_task=1
    )
    with tm._client(results, **overrides) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = support.create_task(client, headers)
        plan = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert plan.status_code == 200, plan.text
        children = plan.json()["subtasks"]
        workspace = support.prepare_workspace(workspace_base, root["id"])
        implementation = support.child_by_service(children, "TC-SVC-03")
        support.grant_t2_tools(client, headers, api_engine)
        support.set_child_budgets(client, headers, [implementation])
        response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "t2_loop_limit_reached"
        assert len(provider.requests) == 3
        with Session(api_engine) as session:
            failed = session.get(Task, UUID(implementation["id"]))
            assert failed is not None and failed.status.value == "failed"
            executions = list(
                session.scalars(
                    select(ToolExecution).where(ToolExecution.task_id == UUID(implementation["id"]))
                )
            )
            assert [row.tool_name for row in executions] == ["repo.read"]
            assert "NotImplementedError" in (workspace / "math_utils.py").read_text(
                encoding="utf-8"
            )
            assert session.scalar(select(func.count()).select_from(Output)) == 0


def test_t2_git_branch_creation_then_write_on_approved_branch(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [
        tm._result(support.T2_PLAN_PAYLOAD),
        tm._result(
            support.tool_action(
                "git.create_branch", {"name": "t2/feature"}, "create the approved branch"
            )
        ),
        tm._result(
            support.tool_action(
                "repo.write",
                {
                    "path": "math_utils.py",
                    "content": "def add(a: int, b: int) -> int:\n    return a + b\n",
                },
                "write on the approved branch",
            )
        ),
        tm._result(
            support.tool_action(
                "tests.run", {"paths": ["test_math_utils.py"], "timeout_seconds": 30}, "run tests"
            )
        ),
        tm._result({"action": "final", "result": support.implementation_final_result()}),
    ]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = support.create_task(client, headers)
        plan = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert plan.status_code == 200, plan.text
        children = plan.json()["subtasks"]
        workspace = support.prepare_workspace(workspace_base, root["id"], branch="main")
        implementation = support.child_by_service(children, "TC-SVC-03")
        support.grant_t2_tools(
            client,
            headers,
            api_engine,
            software_tools=(
                "repo.read",
                "repo.write",
                "tests.run",
                "git.create_branch",
            ),
            qa_tools=("repo.read", "tests.run"),
        )
        support.set_child_budgets(client, headers, [implementation])
        response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["task"]["status"] == "completed"
        assert len(provider.requests) == 5
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=workspace,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert branch == "t2/feature"
        assert "return a + b" in (workspace / "math_utils.py").read_text(encoding="utf-8")
        with Session(api_engine) as session:
            rows = list(
                session.scalars(
                    select(ToolExecution)
                    .where(ToolExecution.task_id == UUID(implementation["id"]))
                    .order_by(ToolExecution.created_at.asc())
                )
            )
            by_tool = {row.tool_name: row for row in rows}
            assert set(by_tool) == {"git.create_branch", "repo.write", "tests.run"}
            assert all(row.permission_decision == "allowed" for row in rows)
            assert all(row.success is True for row in rows)
            assert by_tool["tests.run"].result_summary["sandbox"]["network_mode"] == "none"


def test_t2_service_binding_refuses_wrong_role_before_any_model_call(
    api_engine: Engine, workspace_base: Path
) -> None:
    tm._seed(api_engine)
    results = [tm._result(support.T2_PLAN_PAYLOAD)]
    with tm._client(results, **support.t2_settings_overrides(workspace_base)) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = support.create_task(client, headers)
        plan = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert plan.status_code == 200, plan.text
        children = plan.json()["subtasks"]
        implementation = support.child_by_service(children, "TC-SVC-03")
        support.prepare_workspace(workspace_base, root["id"])
        support.grant_t2_tools(client, headers, api_engine)
        response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-qa-engineer"},
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"]["code"] == "specialist_invalid_task_state"
        assert "执行角色" in response.json()["detail"]["message"]
        assert len(provider.requests) == 1
        with Session(api_engine) as session:
            task = session.get(Task, UUID(implementation["id"]))
            assert task is not None and task.status.value == "assigned"
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Output)
                    .where(Output.task_id == UUID(implementation["id"]))
                )
                == 0
            )
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(ToolExecution)
                    .where(ToolExecution.task_id == UUID(implementation["id"]))
                )
                == 0
            )
