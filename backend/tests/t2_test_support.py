from __future__ import annotations

import os
import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import test_manager_api as tm  # noqa: E402
from ai_company.db.models import Agent  # noqa: E402
from ai_company.services.technology_center import (  # noqa: E402
    T2_TOOL_NAMES_BY_ROLE,
    TECH_QA_ENGINEER_SLUG,
    TECH_SOFTWARE_ENGINEER_SLUG,
)

T2_SANDBOX_IMAGE = os.getenv("T2_SANDBOX_IMAGE", "aic001-t2-sandbox:pytest-9.2.0")
T2_SANDBOX_IMAGE_ID = os.getenv("T2_SANDBOX_IMAGE_ID")


def sandbox_env_configured() -> bool:
    return bool(T2_SANDBOX_IMAGE_ID) and shutil.which("docker") is not None


def t2_settings_overrides(workspace: str | Path, **extra: object) -> dict[str, Any]:
    if not T2_SANDBOX_IMAGE_ID:
        raise RuntimeError("T2_SANDBOX_IMAGE_ID is required for T2 tests")
    values: dict[str, Any] = {
        "tool_workspace_root": str(workspace),
        "t2_runtime_enabled": True,
        "t2_tool_loop_enabled": True,
        "t2_sandbox_enabled": True,
        "t2_sandbox_image": T2_SANDBOX_IMAGE,
        "t2_sandbox_image_id": T2_SANDBOX_IMAGE_ID,
        "t2_sandbox_max_exec_seconds": 60,
        "t2_tool_loop_timeout_seconds": 300,
        "manager_max_input_chars": 20_000,
        "specialist_max_input_chars": 40_000,
        "model_task_budget_usd": Decimal("0.50"),
        "model_daily_budget_cny": Decimal("20.00"),
    }
    values.update(extra)
    return values


def tool_action(tool_name: str, arguments: dict[str, Any], reason: str = "") -> dict[str, Any]:
    return {"action": "tool", "tool_name": tool_name, "arguments": arguments, "reason": reason}


def implementation_final_result() -> dict[str, Any]:
    return {
        "summary": "已实现 math_utils.add 并通过现有测试。",
        "approach": "将占位实现替换为直接返回 a+b，并运行测试。",
        "changes": [{"path": "math_utils.py", "change_summary": "实现 add 函数返回 a+b。"}],
        "tests": [
            {
                "paths": ["test_math_utils.py"],
                "outcome": "passed",
                "note": "由服务端真实 tests.run 结果覆盖。",
            }
        ],
        "limitations": ["仅验证小型临时仓库。"],
        "next_steps": ["由独立技术 QA 验证。"],
        "requires_human_approval": True,
    }


def qa_final_result(verdict: str = "pass") -> dict[str, Any]:
    return {
        "summary": "独立运行测试并核对实现结果。" if verdict == "pass" else "独立验证未通过。",
        "verdict": verdict,
        "checks": [
            {
                "name": "pytest 真实执行",
                "method": "tests.run",
                "outcome": "passed" if verdict == "pass" else "failed",
                "detail": "服务端校验真实测试结果。",
            }
        ],
        "blocking_issues": [] if verdict == "pass" else ["测试/验收未通过"],
        "limitations": ["仅在临时隔离仓库验证。"],
        "requires_human_approval": True,
    }


T2_PLAN_PAYLOAD = {
    "task_summary": "在隔离临时仓库实现 math_utils.add，并由独立技术 QA 验证。",
    "goal": "完成实际代码修改、真实测试运行和独立技术 QA。",
    "assumptions": ["仅操作临时仓库，不访问生产/网络/密钥。"],
    "constraints": ["仅使用批准的 T2 工具和隔离沙箱。"],
    "deliverables": ["实现结果", "独立 QA 结果"],
    "subtasks": [
        {
            "key": "implementation",
            "title": "实现 math_utils.add",
            "objective": "修改 math_utils.py，使 add(a,b) 返回 a+b，并运行现有 pytest 测试。",
            "department_code": "technology_automation",
            "priority": 1,
            "expected_output": "代码变更、实际测试结果和限制说明。",
            "acceptance_criteria": ["test_math_utils.py 实际通过", "给出真实变更摘要"],
            "technology_service_id": "TC-SVC-03",
        },
        {
            "key": "independent_qa",
            "title": "独立验证 math_utils.add",
            "objective": "只读代码并真实运行测试，独立给出 QA 结论。",
            "department_code": "technology_automation",
            "priority": 2,
            "expected_output": "独立技术 QA 结论、真实测试证据。",
            "acceptance_criteria": ["实际运行测试", "不得修改实现代码或自我批准"],
            "technology_service_id": "TC-SVC-04",
        },
    ],
}


def create_task(
    client: Any,
    headers: dict[str, str],
    *,
    title: str = "T2隔离技术任务：实现并验证 math_utils.add",
    description: str = (
        "在临时仓库实现 math_utils.add，运行 pytest 并由独立技术 QA 验证；"
        "禁止生产、网络、密钥操作。"
    ),
    input_data: dict[str, Any] | None = None,
    priority: int = 2,
) -> dict[str, Any]:
    response = client.post(
        f"{tm.API}/tasks",
        headers=headers,
        json={
            "title": title,
            "description": description,
            "priority": priority,
            "input_data": input_data
            if input_data is not None
            else {
                "target_file": "math_utils.py",
                "test_file": "test_math_utils.py",
                "environment": "temporary isolated T2 repository",
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def prepare_workspace(
    base: Path,
    root_id: str,
    *,
    branch: str = "t2/feature",
    test_content: str | None = None,
) -> Path:
    workspace = base / root_id
    workspace.mkdir(parents=True, exist_ok=True)
    workflow = (
        ("README.md", "# T2 isolated execution repository\n"),
        (
            "math_utils.py",
            "def add(a: int, b: int) -> int:\n    raise NotImplementedError\n",
        ),
        (
            "test_math_utils.py",
            test_content
            if test_content is not None
            else "from math_utils import add\n\n"
            "def test_add_positive():\n    assert add(2, 3) == 5\n\n"
            "def test_add_negative():\n    assert add(-1, 1) == 0\n",
        ),
    )
    for name, content in workflow:
        (workspace / name).write_text(content, encoding="utf-8")
    env = os.environ.copy()
    env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    commands = [
        ["git", "init", "-q", "-b", branch],
        ["git", "config", "user.name", "AI-Company T2 Test"],
        ["git", "config", "user.email", "t2-test@example.com"],
        ["git", "config", "commit.gpgsign", "false"],
        ["git", "add", "--", "README.md", "math_utils.py", "test_math_utils.py"],
        ["git", "commit", "-q", "-m", "initial T2 isolated repository"],
    ]
    for command in commands:
        result = subprocess.run(
            command,
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, (command, result.stdout, result.stderr)
    return workspace


def agent_ids(engine: Any) -> dict[str, str]:
    with Session(engine) as session:
        rows = session.scalars(
            select(Agent).where(
                Agent.slug.in_([TECH_SOFTWARE_ENGINEER_SLUG, TECH_QA_ENGINEER_SLUG])
            )
        ).all()
        return {row.slug: str(row.id) for row in rows}


def grant_t2_tools(
    client: Any,
    headers: dict[str, str],
    engine: Any,
    *,
    branch_prefix: str = "t2/",
    software_tools: tuple[str, ...] | None = None,
    qa_tools: tuple[str, ...] | None = None,
) -> None:
    ids = agent_ids(engine)
    permissions = {
        "allowed_paths": ["."],
        "allowed_branch_prefixes": [branch_prefix],
        "max_timeout_seconds": 60,
        "max_calls_per_task": 20,
        "max_read_bytes": 20_000,
    }
    for slug, tools in T2_TOOL_NAMES_BY_ROLE.items():
        if slug == TECH_QA_ENGINEER_SLUG:
            selected = qa_tools if qa_tools is not None else tools
        elif software_tools is not None:
            selected = software_tools
        else:
            selected = tools
        for tool in selected:
            response = client.put(
                f"{tm.API}/tools/grants/{ids[slug]}/{tool}",
                headers=headers,
                json={
                    "description": "T2 controlled test grant",
                    "permissions": permissions,
                    "is_enabled": True,
                },
            )
            assert response.status_code in {200, 201}, response.text


def child_by_service(subtasks: list[dict[str, Any]], service_id: str) -> dict[str, Any]:
    for subtask in subtasks:
        binding = subtask.get("input_data", {}).get("technology_service") or {}
        if binding.get("service_id") == service_id:
            return subtask
    raise AssertionError(f"missing T2 subtask for {service_id}")


def set_child_budgets(
    client: Any,
    headers: dict[str, str],
    children: list[dict[str, Any]],
    *,
    cost_limit: str = "0.50",
) -> None:
    for child in children:
        response = client.patch(
            f"{tm.API}/tasks/{child['id']}",
            headers=headers,
            json={"cost_limit_usd": cost_limit},
        )
        assert response.status_code == 200, response.text


def uuid_of(value: str) -> UUID:
    return UUID(value)
