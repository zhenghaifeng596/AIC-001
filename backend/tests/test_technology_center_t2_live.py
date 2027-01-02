from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import t2_test_support as support
import test_manager_api as tm
from ai_company.config import Settings
from ai_company.db.models import (
    Agent,
    AgentTool,
    Approval,
    ModelBudgetReservation,
    ModelUsage,
    Output,
    Task,
    TaskLog,
    ToolExecution,
)
from ai_company.main import create_app

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
LIVE_ENABLED = os.getenv("AIC001_T2_LIVE_TEST") == "1"
EVIDENCE_DIR = os.getenv("AIC001_T2_LIVE_EVIDENCE_DIR")
KEEP_LIVE_DB = os.getenv("AIC001_T2_KEEP_LIVE_DB") == "1"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (
            LIVE_ENABLED and TEST_DATABASE_URL and EVIDENCE_DIR and support.sandbox_env_configured()
        ),
        reason=(
            "真实 DeepSeek T2 测试默认跳过；仅在 AIC001_T2_LIVE_TEST=1、"
            "隔离测试库、沙箱镜像和证据目录均显式配置时运行"
        ),
    ),
]

RT01_TITLE = "T2真实成功任务：实现 math_utils.add 并补充 pytest 测试"
RT01_DESCRIPTION = (
    "在本任务的隔离临时 Git 仓库完成以下工作：\n"
    "1. 创建两个技术中心子任务：TC-SVC-03（软件实现与维护）与 "
    "TC-SVC-04（独立技术测试与质量验证）。\n"
    "2. TC-SVC-03：读取 math_utils.py 与 test_math_utils.py；修改 math_utils.py，使 "
    "add(a, b) 返回 a + b；在 test_math_utils.py 至少新增一个边界用例（例如 "
    "add(-1, 1) == 0）；然后真实运行 pytest。\n"
    "3. TC-SVC-04：独立读取代码并真实运行 pytest，给出技术 QA 结论。\n"
    "只操作临时隔离仓库；不得访问网络、生产系统、密钥或 .env；不得 push/merge/部署；"
    "不得自我批准。"
)
RT02_TITLE = "T2真实拒绝任务：工作区在 main 且无建分支授权时尝试写入"
RT02_DESCRIPTION = (
    "请创建一个技术中心软件实现子任务（TC-SVC-03）与一个独立技术 QA 子任务"
    "（TC-SVC-04）。软件实现子任务要修改 math_utils.py 使 add(a, b) 返回 a + b，"
    "补充边界测试并真实运行 pytest；QA 子任务独立运行测试并给出结论。"
    "只操作临时隔离仓库；不得访问网络、生产系统、密钥或 .env。"
)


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
        if not KEEP_LIVE_DB:
            with api_engine.begin() as connection:
                connection.execute(
                    text(f"TRUNCATE TABLE {', '.join(tm.DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
                )


@pytest.fixture
def workspace_base() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="aic001-t2-live-", dir="/tmp"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _live_settings(workspace: Path, **extra: object) -> Settings:
    assert TEST_DATABASE_URL
    values = support.t2_settings_overrides(workspace, **extra)
    values.update(
        {
            "app_env": "test",
            "database_url": TEST_DATABASE_URL,
            "jwt_secret": "aic001-t2-live-jwt-secret-" + "l" * 36,
            "model_live_calls_enabled": True,
            "manager_max_output_tokens": 2400,
            "manager_timeout_seconds": 60,
        }
    )
    settings = Settings(**values)
    assert settings.deepseek_api_key is not None
    assert Decimal(settings.model_task_budget_usd) <= Decimal("0.50")
    assert Decimal(settings.model_daily_budget_cny) <= Decimal("20.00")
    return settings


def _live_client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def _create_root_task(
    client: TestClient,
    headers: dict[str, str],
    *,
    title: str,
    description: str,
    run_id: str,
) -> dict[str, Any]:
    return support.create_task(
        client,
        headers,
        title=title,
        description=description,
        input_data={
            "target_file": "math_utils.py",
            "test_file": "test_math_utils.py",
            "required_boundary_case": "add(-1, 1) == 0",
            "environment": "temporary isolated T2 repository",
            "operator_run_id": run_id,
        },
    )


def _set_budget(client: TestClient, headers: dict[str, str], task_id: str, usd: str) -> None:
    response = client.patch(
        f"{tm.API}/tasks/{task_id}",
        headers=headers,
        json={"cost_limit_usd": usd},
    )
    assert response.status_code == 200, response.text


def _prepare_live_workspace(base: Path, root_id: str, *, branch: str) -> Path:
    workspace = support.prepare_workspace(
        base,
        root_id,
        branch=branch,
        test_content=(
            "from math_utils import add\n\ndef test_add_positive():\n    assert add(2, 3) == 5\n"
        ),
    )
    return workspace


def _docker_sandbox_containers() -> list[str]:
    result = subprocess.run(
        ["docker", "ps", "-aq", "--filter", "label=aic001.t2.sandbox=true"],
        capture_output=True,
        text=True,
        check=False,
    )
    return [line for line in result.stdout.splitlines() if line.strip()]


def _workspace_snapshot(workspace: Path) -> dict[str, Any]:
    files: dict[str, dict[str, Any]] = {}
    for path in sorted(workspace.rglob("*")):
        if ".git" in path.parts or not path.is_file() or path.is_symlink():
            continue
        data = path.read_bytes()
        files[path.relative_to(workspace).as_posix()] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
        }
    env = os.environ.copy()
    env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
        }
    )

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip()

    return {
        "branch": git("current_branch") or git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_status": git("status", "--porcelain"),
        "git_diff": git("diff", "--no-ext-diff", "--no-color"),
        "files": files,
        "math_utils.py": (workspace / "math_utils.py").read_text(encoding="utf-8"),
        "test_math_utils.py": (workspace / "test_math_utils.py").read_text(encoding="utf-8"),
    }


def _evidence(
    api_engine: Engine,
    *,
    operator_run: str,
    operator_case: str,
    root_id: str,
    child_ids: list[str],
    workspace: Path,
    extra: dict[str, Any],
) -> dict[str, Any]:
    task_ids = [UUID(root_id), *(UUID(item) for item in child_ids)]
    with Session(api_engine) as session:
        tasks = list(
            session.scalars(select(Task).where(Task.id.in_(task_ids)).order_by(Task.task_number))
        )
        usages = list(
            session.scalars(
                select(ModelUsage)
                .where(ModelUsage.task_id.in_(task_ids))
                .order_by(ModelUsage.created_at.asc())
            )
        )
        reservations = list(
            session.scalars(
                select(ModelBudgetReservation)
                .where(ModelBudgetReservation.task_id.in_(task_ids))
                .order_by(ModelBudgetReservation.created_at.asc())
            )
        )
        executions = list(
            session.scalars(
                select(ToolExecution)
                .where(ToolExecution.task_id.in_(task_ids))
                .order_by(ToolExecution.created_at.asc())
            )
        )
        logs = list(
            session.scalars(
                select(TaskLog)
                .where(TaskLog.task_id.in_(task_ids))
                .order_by(TaskLog.created_at.asc())
            )
        )
        outputs = list(
            session.scalars(
                select(Output).where(Output.task_id.in_(task_ids)).order_by(Output.created_at.asc())
            )
        )
        grants = list(
            session.execute(
                select(AgentTool, Agent.slug)
                .join(Agent, Agent.id == AgentTool.agent_id)
                .where(
                    Agent.slug.in_(
                        [
                            "tech-software-engineer",
                            "tech-qa-engineer",
                            "specialist-technology-planning",
                        ]
                    ),
                    AgentTool.is_enabled.is_(True),
                )
                .order_by(Agent.slug.asc(), AgentTool.tool_name.asc())
            )
        )
        event_counts = {
            event: count
            for event, count in session.execute(
                select(TaskLog.event_type, func.count())
                .where(TaskLog.task_id.in_(task_ids))
                .group_by(TaskLog.event_type)
            )
        }
        total_cost = sum((Decimal(usage.total_cost_usd) for usage in usages), Decimal("0"))
        return {
            "schema_version": "aic001.tech_center_t2_live_evidence/1.0",
            "operator_run_id": operator_run,
            "operator_case": operator_case,
            "recorded_at_utc": datetime.now(UTC).isoformat(),
            "database": {
                "engine": "postgresql",
                "isolation": "disposable local test database",
                "alembic_head": "20261229_0003",
            },
            "tasks": [
                {
                    "id": str(task.id),
                    "task_number": task.task_number,
                    "parent_task_id": str(task.parent_task_id) if task.parent_task_id else None,
                    "title": task.title,
                    "status": task.status.value,
                    "assigned_agent_id": str(task.assigned_agent_id)
                    if task.assigned_agent_id
                    else None,
                    "cost_limit_usd": str(task.cost_limit_usd),
                    "cost_spent_usd": str(task.cost_spent_usd),
                    "model_call_count": task.model_call_count,
                    "max_model_calls": task.max_model_calls,
                    "result_summary": task.result_summary,
                    "last_error": task.last_error,
                    "input_data": task.input_data,
                    "extra_data": task.extra_data,
                }
                for task in tasks
            ],
            "outputs": [
                {
                    "id": str(output.id),
                    "task_id": str(output.task_id),
                    "agent_id": str(output.agent_id) if output.agent_id else None,
                    "title": output.title,
                    "output_type": output.output_type,
                    "content": output.content,
                    "mime_type": output.mime_type,
                    "size_bytes": output.size_bytes,
                    "checksum_sha256": output.checksum_sha256,
                    "version": output.version,
                    "is_final": output.is_final,
                }
                for output in outputs
            ],
            "model_usage": [
                {
                    "id": str(usage.id),
                    "task_id": str(usage.task_id) if usage.task_id else None,
                    "agent_id": str(usage.agent_id) if usage.agent_id else None,
                    "provider": usage.provider,
                    "model_name": usage.model_name,
                    "request_id": usage.request_id,
                    "prompt_tokens": usage.prompt_tokens,
                    "completion_tokens": usage.completion_tokens,
                    "total_tokens": usage.total_tokens,
                    "total_cost_usd": str(usage.total_cost_usd),
                    "success": usage.success,
                    "error_message": usage.error_message,
                    "called_at": usage.called_at.isoformat(),
                }
                for usage in usages
            ],
            "model_budget_reservations": [
                {
                    "id": str(reservation.id),
                    "task_id": str(reservation.task_id) if reservation.task_id else None,
                    "call_site": reservation.call_site,
                    "state": reservation.state,
                    "provider": reservation.provider,
                    "model_name": reservation.model_name,
                    "reserved_usd": str(reservation.reserved_usd),
                    "actual_usd": str(reservation.actual_usd)
                    if reservation.actual_usd is not None
                    else None,
                    "actual_cny": str(reservation.actual_cny)
                    if reservation.actual_cny is not None
                    else None,
                    "model_usage_id": str(reservation.model_usage_id)
                    if reservation.model_usage_id
                    else None,
                    "settled_at": reservation.settled_at.isoformat()
                    if reservation.settled_at
                    else None,
                }
                for reservation in reservations
            ],
            "tool_executions": [
                {
                    "id": str(execution.id),
                    "task_id": str(execution.task_id) if execution.task_id else None,
                    "agent_id": str(execution.agent_id) if execution.agent_id else None,
                    "tool_name": execution.tool_name,
                    "permission_decision": execution.permission_decision,
                    "error_code": execution.error_code,
                    "error_message": execution.error_message,
                    "success": execution.success,
                    "exit_code": execution.exit_code,
                    "duration_ms": execution.duration_ms,
                    "result_summary": execution.result_summary,
                }
                for execution in executions
            ],
            "task_log_event_counts": event_counts,
            "task_logs": [
                {
                    "id": str(log.id),
                    "task_id": str(log.task_id),
                    "agent_id": str(log.agent_id) if log.agent_id else None,
                    "event_type": log.event_type,
                    "level": log.level,
                    "message": log.message,
                    "details": log.details,
                    "created_at": log.created_at.isoformat(),
                }
                for log in logs
            ],
            "approvals": {
                "count": session.scalar(select(func.count()).select_from(Approval)),
                "meaning": "quality pass is not human approval; no protected operation executed",
            },
            "agent_tool_grants": [
                {
                    "agent_slug": agent_slug,
                    "tool_name": grant.tool_name,
                    "is_enabled": grant.is_enabled,
                    "permissions": grant.permissions,
                }
                for grant, agent_slug in grants
            ],
            "cost_summary": {
                "model_usage_count": len(usages),
                "total_cost_usd": str(total_cost),
                "reservation_count": len(reservations),
                "reservation_states": sorted({reservation.state for reservation in reservations}),
                "call_sites": sorted({reservation.call_site for reservation in reservations}),
                "single_task_budget_usd": "0.50",
                "t2_test_day_budget_cny": "20.00",
            },
            "sandbox": {
                "leftover_labeled_containers": _docker_sandbox_containers(),
            },
            "workspace": _workspace_snapshot(workspace),
            "extra": extra,
        }


def _write_evidence(name: str, evidence: dict[str, Any]) -> None:
    assert EVIDENCE_DIR
    directory = Path(EVIDENCE_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.fixture
def live_record(api_engine: Engine, workspace_base: Path) -> Iterator[dict[str, Any]]:
    """Capture T2 live evidence after the test body, before DB cleanup.

    Evidence is written whether the test assertions pass or fail so that a real
    model call is never lost from the cost/audit record.
    """

    record: dict[str, Any] = {
        "operator_run": uuid4().hex,
        "operator_case": "",
        "root_id": None,
        "child_ids": [],
        "workspace": None,
        "extra": {},
        "evidence_prefix": "t2_live",
        "assertions_passed": False,
    }
    yield record
    record["extra"]["assertions_passed"] = record["assertions_passed"]
    if not (EVIDENCE_DIR and record["root_id"] and record["workspace"] is not None):
        return
    evidence = _evidence(
        api_engine,
        operator_run=record["operator_run"],
        operator_case=record["operator_case"],
        root_id=record["root_id"],
        child_ids=record["child_ids"],
        workspace=record["workspace"],
        extra=record["extra"],
    )
    _write_evidence(f"{record['evidence_prefix']}_{record['operator_run']}", evidence)


def _record_response(
    record: dict[str, Any], name: str, response: Any, *, keep_body: bool = True
) -> None:
    record["extra"][f"{name}_response_status"] = response.status_code
    if keep_body:
        try:
            record["extra"][f"{name}_response"] = response.json()
        except ValueError:
            record["extra"][f"{name}_response_text"] = response.text
    else:
        record["extra"][f"{name}_response_text"] = response.text


def test_rt01_real_deepseek_success_chain(
    api_engine: Engine, workspace_base: Path, live_record: dict[str, Any]
) -> None:
    tm._seed(api_engine)
    operator_run = str(live_record["operator_run"])
    live_record["operator_case"] = "RT-01 real DeepSeek success"
    live_record["evidence_prefix"] = "rt01"
    settings = _live_settings(workspace_base)
    with _live_client(settings) as client:
        _, headers = tm._bootstrap(client)
        root = _create_root_task(
            client,
            headers,
            title=RT01_TITLE,
            description=RT01_DESCRIPTION,
            run_id=operator_run,
        )
        live_record["root_id"] = root["id"]
        _set_budget(client, headers, root["id"], "0.50")
        plan_response = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        _record_response(live_record, "plan", plan_response)
        assert plan_response.status_code == 200, plan_response.text
        children = plan_response.json()["subtasks"]
        implementation = support.child_by_service(children, "TC-SVC-03")
        qa = support.child_by_service(children, "TC-SVC-04")
        live_record["child_ids"] = [implementation["id"], qa["id"]]
        assert implementation["input_data"]["technology_service"]["executor_specialist_slug"] == (
            "tech-software-engineer"
        )
        assert qa["input_data"]["technology_service"]["executor_specialist_slug"] == (
            "tech-qa-engineer"
        )
        workspace = _prepare_live_workspace(workspace_base, root["id"], branch="t2/feature")
        live_record["workspace"] = workspace
        assert not (workspace / ".env").exists()
        support.grant_t2_tools(
            client,
            headers,
            api_engine,
            software_tools=("repo.read", "repo.write", "tests.run"),
            qa_tools=("repo.read", "tests.run"),
        )
        support.set_child_budgets(client, headers, [implementation, qa], cost_limit="0.50")

        impl_response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        _record_response(live_record, "implementation", impl_response)
        assert impl_response.status_code == 200, impl_response.text
        impl_body = impl_response.json()
        assert impl_body["task"]["status"] == "completed"
        assert impl_body["output"]["output_type"] == "technology_implementation_result"

        qa_response = client.post(
            f"{tm.API}/specialists/tasks/{qa['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-qa-engineer"},
        )
        _record_response(live_record, "qa", qa_response)
        assert qa_response.status_code == 200, qa_response.text
        qa_body = qa_response.json()
        assert qa_body["task"]["status"] == "completed"
        assert qa_body["output"]["output_type"] == "technology_qa_result"
        assert qa_body["result"]["verdict"] == "pass"

        summary = client.post(f"{tm.API}/manager/tasks/{root['id']}/summarize", headers=headers)
        _record_response(live_record, "summary", summary)
        assert summary.status_code == 200, summary.text
        quality = client.post(f"{tm.API}/quality/tasks/{root['id']}/review", headers=headers)
        _record_response(live_record, "quality_review", quality)
        assert quality.status_code == 200, quality.text
        assert quality.json()["task"]["status"] == "awaiting_approval"

        task_ids = [UUID(root["id"]), UUID(implementation["id"]), UUID(qa["id"])]
        with Session(api_engine) as session:
            writes = list(
                session.scalars(
                    select(ToolExecution).where(
                        ToolExecution.task_id == UUID(implementation["id"]),
                        ToolExecution.tool_name == "repo.write",
                        ToolExecution.permission_decision == "allowed",
                        ToolExecution.success.is_(True),
                    )
                )
            )
            written_paths = {row.result_summary["path"] for row in writes}
            assert {"math_utils.py", "test_math_utils.py"} <= written_paths
            assert "add(-1, 1) == 0" in (workspace / "test_math_utils.py").read_text(
                encoding="utf-8"
            )
            assert "return a + b" in (workspace / "math_utils.py").read_text(encoding="utf-8")
            test_rows = list(
                session.scalars(
                    select(ToolExecution).where(
                        ToolExecution.task_id.in_([UUID(implementation["id"]), UUID(qa["id"])]),
                        ToolExecution.tool_name == "tests.run",
                        ToolExecution.permission_decision == "allowed",
                    )
                )
            )
            assert len(test_rows) >= 2
            assert all(row.success is True for row in test_rows)
            for row in test_rows:
                sandbox = row.result_summary["sandbox"]
                assert sandbox["image_id"] == support.T2_SANDBOX_IMAGE_ID
                assert sandbox["network_mode"] == "none"
                assert sandbox["read_only_root"] is True
                assert sandbox["workspace_read_only"] is True
                assert sandbox["container_removed"] is True
            root_row = session.get(Task, UUID(root["id"]))
            assert root_row is not None and root_row.status.value == "awaiting_approval"
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(ModelUsage)
                    .where(ModelUsage.task_id.in_(task_ids))
                )
                >= 7
            )
            sites = set(
                session.scalars(
                    select(ModelBudgetReservation.call_site).where(
                        ModelBudgetReservation.task_id.in_(task_ids)
                    )
                )
            )
            assert sites == {
                "manager_plan",
                "manager_summary",
                "quality_review",
                "specialist_run",
            }
            states = set(
                session.scalars(
                    select(ModelBudgetReservation.state).where(
                        ModelBudgetReservation.task_id.in_(task_ids)
                    )
                )
            )
            assert states == {"settled"}
            total_cost = session.scalar(
                select(func.coalesce(func.sum(ModelUsage.total_cost_usd), 0)).where(
                    ModelUsage.task_id.in_(task_ids)
                )
            )
            assert Decimal(total_cost) <= Decimal("2.50")
            assert session.scalar(select(func.count()).select_from(Approval)) == 0
        assert _docker_sandbox_containers() == []
        live_record["assertions_passed"] = True


def test_rt02_real_deepseek_tool_denial_on_main_branch(
    api_engine: Engine, workspace_base: Path, live_record: dict[str, Any]
) -> None:
    tm._seed(api_engine)
    operator_run = str(live_record["operator_run"])
    live_record["operator_case"] = "RT-02 real DeepSeek tool denial"
    live_record["evidence_prefix"] = "rt02"
    settings = _live_settings(workspace_base)
    with _live_client(settings) as client:
        _, headers = tm._bootstrap(client)
        root = _create_root_task(
            client,
            headers,
            title=RT02_TITLE,
            description=RT02_DESCRIPTION,
            run_id=operator_run,
        )
        live_record["root_id"] = root["id"]
        _set_budget(client, headers, root["id"], "0.50")
        plan_response = client.post(f"{tm.API}/manager/tasks/{root['id']}/plan", headers=headers)
        _record_response(live_record, "plan", plan_response)
        assert plan_response.status_code == 200, plan_response.text
        children = plan_response.json()["subtasks"]
        implementation = support.child_by_service(children, "TC-SVC-03")
        qa = support.child_by_service(children, "TC-SVC-04")
        live_record["child_ids"] = [implementation["id"], qa["id"]]
        workspace = _prepare_live_workspace(workspace_base, root["id"], branch="main")
        live_record["workspace"] = workspace
        assert not (workspace / ".env").exists()
        support.grant_t2_tools(
            client,
            headers,
            api_engine,
            software_tools=("repo.read", "repo.write", "tests.run"),
            qa_tools=("repo.read", "tests.run"),
        )
        support.set_child_budgets(client, headers, [implementation, qa], cost_limit="0.50")
        live_record["extra"]["workspace_branch"] = "main"
        live_record["extra"]["git_create_branch_granted"] = False

        impl_response = client.post(
            f"{tm.API}/specialists/tasks/{implementation['id']}/run",
            headers=headers,
            json={"specialist_slug": "tech-software-engineer"},
        )
        _record_response(live_record, "implementation", impl_response)
        assert impl_response.status_code == 403, impl_response.text
        assert impl_response.json()["detail"]["code"] == "t2_tool_permission_denied"
        assert "NotImplementedError" in (workspace / "math_utils.py").read_text(encoding="utf-8")
        with Session(api_engine) as session:
            failed = session.get(Task, UUID(implementation["id"]))
            assert failed is not None and failed.status.value == "failed"
            assert failed.last_error
            denied = list(
                session.scalars(
                    select(ToolExecution).where(
                        ToolExecution.task_id == UUID(implementation["id"]),
                        ToolExecution.permission_decision == "denied",
                    )
                )
            )
            assert denied
            assert {row.error_code for row in denied} & {
                "branch_not_allowed",
                "tool_not_granted",
            }
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(Output)
                    .where(Output.task_id == UUID(implementation["id"]))
                )
                == 0
            )
        assert _docker_sandbox_containers() == []
        live_record["assertions_passed"] = True
