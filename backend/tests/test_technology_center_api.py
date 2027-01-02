from __future__ import annotations

import copy
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import test_manager_api as tm
import test_specialists_api as ts
from ai_company.db.models import Agent, AgentTool, Approval, Department, Output, Task, TaskLog

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

TECH_SOLUTION_PLAN = {
    "task_summary": "为内部技术请求设计一个受控、可审核的技术方案流程。",
    "goal": "形成覆盖任务受理、技术方案、人工审批边界的T1技术方案设计。",
    "assumptions": ["只进行设计，不实施真实工具调用或部署。"],
    "constraints": ["不得写代码、调用工具、部署或修改生产数据。"],
    "deliverables": ["技术方案设计草案", "人工审批项清单"],
    "subtasks": [
        {
            "key": "technology_solution",
            "title": "形成技术需求受理方案",
            "objective": "设计技术需求受理、任务分配与人工审批边界的可审核方案。",
            "department_code": "technology_automation",
            "priority": 1,
            "expected_output": "技术方案草案、实施步骤和人工审批项。",
            "acceptance_criteria": ["明确设计边界，不声称已实施或调用工具。"],
            "technology_service_id": "TC-SVC-01",
        }
    ],
}
AUTOMATION_PLAN = {
    "task_summary": "为内部审批流程设计一个可审核的自动化流程。",
    "goal": "形成触发器、步骤、审批关口和失败处理设计。",
    "assumptions": ["n8n尚未配置，本任务只做设计。"],
    "constraints": ["不得配置n8n、发送消息或调用外部系统。"],
    "deliverables": ["自动化流程设计草案"],
    "subtasks": [
        {
            "key": "automation_design",
            "title": "设计内部审批自动化流程",
            "objective": "定义审批流程的触发、步骤、幂等和人工审批关口。",
            "department_code": "technology_automation",
            "priority": 1,
            "expected_output": "自动化流程设计草案与边界说明。",
            "acceptance_criteria": ["包含审批关口且明确不执行实际流程。"],
            "technology_service_id": "TC-SVC-02",
        }
    ],
}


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


def _create_technology_task(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        f"{API}/tasks",
        headers=headers,
        json={
            "title": "技术中心T1技术需求受理",
            "description": "设计技术需求受理机制，不实施工具执行、部署或生产变更。",
            "priority": 2,
            "input_data": {"request_type": "technical_solution_design", "scope": "design_only"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _tech_center_members(engine: Engine) -> list[Agent]:
    with Session(engine) as session:
        department = session.scalar(
            select(Department).where(Department.code == "technology_automation")
        )
        assert department is not None
        return list(
            session.scalars(select(Agent).where(Agent.department_id == department.id)).all()
        )


def test_technology_solution_flow_reuses_task_chain_and_stops_at_approval_boundary(
    api_engine: Engine,
) -> None:
    organization = tm._seed(api_engine)
    results = [
        tm._result(TECH_SOLUTION_PLAN),
        tm._result(ts.TECH_PLAN_RESULT),
        tm._result(ts.SUMMARY_PAYLOAD),
        tm._result(ts.QUALITY_PASS),
    ]
    with tm._client(results) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = _create_technology_task(client, headers)
        plan_response = client.post(f"{API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert plan_response.status_code == 200, plan_response.text
        planned = plan_response.json()
        assert planned["plan"]["subtasks"][0]["technology_service_id"] == "TC-SVC-01"
        child = planned["subtasks"][0]
        assert child["assigned_agent_id"]
        assert child["department_id"]
        assert child["input_data"]["technology_service"] == {
            "service_id": "TC-SVC-01",
            "name": "技术方案设计",
            "owner_agent_slug": "head-technology-automation",
            "executor_specialist_slug": "specialist-technology-planning",
            "output_type": "technical_plan",
            "status": "AVAILABLE_T1_DESIGN_ONLY",
            "policy_version": "2027-01-02.t2",
        }
        assert len(provider.requests) == 1
        system_prompt = provider.requests[0].messages[0].content
        user_prompt = provider.requests[0].messages[1].content
        assert "technology_service_id" in system_prompt
        assert "<technology_center_services_json>" in user_prompt
        assert "TC-SVC-01" in user_prompt

        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text

        wrong_specialist = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-automation-engineering"},
        )
        assert wrong_specialist.status_code == 409, wrong_specialist.text
        assert wrong_specialist.json()["detail"]["code"] == "specialist_service_assignment_mismatch"
        assert len(provider.requests) == 1

        specialist_path = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-technology-planning"},
        )
        assert specialist_path.status_code == 200, specialist_path.text
        specialist_body = specialist_path.json()
        assert specialist_body["specialist"]["slug"] == "specialist-technology-planning"
        assert specialist_body["output"]["output_type"] == "technical_plan"
        assert specialist_body["task"]["status"] == "completed"

        summary = client.post(f"{API}/manager/tasks/{root['id']}/summarize", headers=headers)
        assert summary.status_code == 200, summary.text
        assert summary.json()["task"]["status"] == "reviewing"

        quality = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert quality.status_code == 200, quality.text
        quality_body = quality.json()
        assert quality_body["review"] == ts.QUALITY_PASS
        assert quality_body["task"]["status"] == "awaiting_approval"
        assert len(provider.requests) == 4

        members = _tech_center_members(api_engine)
        assert len(members) == 5
        assert {member.slug for member in members} == {
            "head-technology-automation",
            "specialist-technology-planning",
            "specialist-automation-engineering",
            "tech-software-engineer",
            "tech-qa-engineer",
        }
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Agent)) == 13
            assert session.scalar(select(func.count()).select_from(AgentTool)) == 0
            assert session.scalar(select(func.count()).select_from(Approval)) == 0
            assert session.scalar(select(func.count()).select_from(Output)) == 1
            log = session.scalar(
                select(TaskLog).where(
                    TaskLog.task_id == UUID(child["id"]),
                    TaskLog.event_type == "manager.subtask_assigned",
                )
            )
            assert log is not None
            assert log.details["technology_service_id"] == "TC-SVC-01"
            stored = session.get(Task, UUID(root["id"]))
            assert stored is not None
            assert stored.status.value == "awaiting_approval"
            assert stored.assigned_agent_id is not None
            assert str(stored.assigned_agent_id) == organization.general_manager_id


def test_automation_design_uses_only_its_bound_specialist(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([tm._result(AUTOMATION_PLAN), tm._result(ts.AUTOMATION_RESULT)]) as (
        client,
        provider,
    ):
        _, headers = tm._bootstrap(client)
        root = _create_technology_task(client, headers)
        planned = client.post(f"{API}/manager/tasks/{root['id']}/plan", headers=headers)
        assert planned.status_code == 200, planned.text
        child = planned.json()["subtasks"][0]
        assert child["input_data"]["technology_service"]["executor_specialist_slug"] == (
            "specialist-automation-engineering"
        )
        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text
        wrong = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-technology-planning"},
        )
        assert wrong.status_code == 409, wrong.text
        assert wrong.json()["detail"]["code"] == "specialist_service_assignment_mismatch"
        run = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-automation-engineering"},
        )
        assert run.status_code == 200, run.text
        assert run.json()["output"]["output_type"] == "automation_design"
        assert run.json()["task"]["status"] == "completed"
        assert len(provider.requests) == 2


def test_technology_service_requires_an_active_service_binding(api_engine: Engine) -> None:
    tm._seed(api_engine)
    missing = copy.deepcopy(TECH_SOLUTION_PLAN)
    missing["subtasks"][0].pop("technology_service_id")
    planned_but_unavailable = copy.deepcopy(TECH_SOLUTION_PLAN)
    planned_but_unavailable["subtasks"][0]["technology_service_id"] = "TC-SVC-03"
    with tm._client([tm._result(missing), tm._result(planned_but_unavailable)]) as (
        client,
        provider,
    ):
        _, headers = tm._bootstrap(client)
        for _payload in (missing, planned_but_unavailable):
            root = _create_technology_task(client, headers)
            response = client.post(f"{API}/manager/tasks/{root['id']}/plan", headers=headers)
            assert response.status_code == 502, response.text
            assert response.json()["detail"]["code"] == "manager_output_invalid"
            with Session(api_engine) as session:
                children = list(
                    session.scalars(
                        select(Task).where(Task.parent_task_id == UUID(root["id"]))
                    ).all()
                )
                assert children == []
        assert len(provider.requests) == 2


def test_t1_tool_workspace_remains_disabled_with_no_default_grants(api_engine: Engine) -> None:
    organization = tm._seed(api_engine)
    with tm._client([]) as (client, provider):
        _, headers = tm._bootstrap(client)
        root = _create_technology_task(client, headers)
        catalog = client.get(f"{API}/tools/catalog", headers=headers)
        assert catalog.status_code == 200, catalog.text
        assert len(catalog.json()["tools"]) == 9
        grants = client.get(f"{API}/tools/grants", headers=headers)
        assert grants.status_code == 200, grants.text
        assert grants.json()["total"] == 0
        blocked = client.post(
            f"{API}/tools/execute",
            headers=headers,
            json={
                "task_id": root["id"],
                "agent_id": organization.general_manager_id,
                "tool_name": "repo.read",
                "arguments": {"path": "README.md"},
            },
        )
        assert blocked.status_code == 503, blocked.text
        assert "TOOL_WORKSPACE_ROOT" in blocked.text
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(AgentTool)) == 0
        assert len(provider.requests) == 0
