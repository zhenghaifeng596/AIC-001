from __future__ import annotations

import copy
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.models import (
    Agent,
    Department,
    ErrorRecord,
    ModelBudgetReservation,
    ModelUsage,
    Task,
)
from ai_company.llm.base import (
    ModelProviderError,
    ModelRequest,
    ModelResult,
    ModelUsageData,
)
from ai_company.main import create_app
from ai_company.services.organization import (
    GENERAL_MANAGER_SLUG,
    OrganizationSeedSummary,
    seed_default_organization,
)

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
    "email": "manager-founder@example.com",
    "display_name": "经理测试创始人",
    "password": "ManagerFounder123!",
}
MEMBER = {
    "email": "manager-member@example.com",
    "display_name": "经理测试成员",
    "password": "ManagerMember123!",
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

PLAN_PAYLOAD = {
    "task_summary": "为 AI 办公产品准备市场调研与内容策划。",
    "goal": "形成一份可审核的市场调研摘要和内容主题框架。",
    "assumptions": ["只基于提供的任务背景，不编造市场数据。"],
    "constraints": ["不得对外发布或产生外部费用。"],
    "deliverables": ["市场调研摘要", "内容主题框架"],
    "subtasks": [
        {
            "key": "market_brief",
            "title": "整理市场概况",
            "objective": "归纳目标客户、需求与竞品分析维度。",
            "department_code": "market_research",
            "priority": 1,
            "expected_output": "市场概况要点与待验证假设。",
            "acceptance_criteria": ["列出至少三个待验证假设。"],
        },
        {
            "key": "content_plan",
            "title": "设计内容主题",
            "objective": "基于市场概况形成内容选题框架。",
            "department_code": "content_marketing",
            "priority": 2,
            "expected_output": "内容选题清单。",
            "acceptance_criteria": ["覆盖至少三个主题方向。"],
        },
    ],
}
SUMMARY_PAYLOAD = {
    "executive_summary": "子任务均已完成，可进入下一步审阅。",
    "key_findings": ["形成两个待审核的草案。"],
    "deliverables": ["市场调研摘要", "内容选题清单"],
    "risks": ["尚未进行事实核查。"],
    "next_actions": ["由人工审阅后决定是否进入正式发布。"],
    "requires_human_approval": True,
}


def _result(payload: dict[str, Any], *, prompt: int = 1200, completion: int = 500) -> ModelResult:
    return ModelResult(
        content=json.dumps(payload, ensure_ascii=False),
        model="deepseek-flash",
        request_id="fake-request-id",
        usage=ModelUsageData(
            prompt_tokens=prompt,
            completion_tokens=completion,
            total_tokens=prompt + completion,
            cached_input_tokens=0,
        ),
        latency_ms=7,
        finish_reason="stop",
    )


class FakeProvider:
    provider_name = "fake-test"

    def __init__(self, results: list[ModelResult | Exception]) -> None:
        self._results = list(results)
        self.requests: list[ModelRequest] = []

    def generate(self, request: ModelRequest) -> ModelResult:
        self.requests.append(request)
        if not self._results:
            raise AssertionError("测试替身没有更多预设响应")
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


def _truncate(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {', '.join(DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
        )


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    _truncate(api_engine)
    try:
        yield
    finally:
        _truncate(api_engine)


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "test",
        "database_url": TEST_DATABASE_URL,
        "jwt_secret": "manager-test-jwt-secret-" + "m" * 40,
        "deepseek_api_key": SecretStr("test-only-not-a-real-key"),
        "deepseek_model": "deepseek-flash",
        "model_live_calls_enabled": True,
        "model_task_budget_usd": Decimal("0.10"),
        "manager_max_calls_per_task": 2,
        "manager_max_subtasks": 6,
        "manager_max_output_tokens": 1200,
        "manager_max_input_chars": 12_000,
        "manager_timeout_seconds": 10,
    }
    values.update(overrides)
    return Settings(**values)


@contextmanager
def _client(
    results: list[ModelResult | Exception] | None = None,
    **settings_overrides: object,
) -> Iterator[tuple[TestClient, FakeProvider]]:
    provider = FakeProvider(results or [])
    app = create_app(_settings(**settings_overrides), model_provider=provider)
    with TestClient(app) as client:
        yield client, provider


def _seed(engine: Engine) -> OrganizationSeedSummary:
    with Session(engine) as session:
        summary = seed_default_organization(session, model_name="deepseek-flash")
        session.commit()
    return summary


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _bootstrap(client: TestClient) -> tuple[dict[str, Any], dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    return response.json(), _login(client, FOUNDER["email"], FOUNDER["password"])


def _create_member(client: TestClient, founder_headers: dict[str, str]) -> dict[str, str]:
    created = client.post(
        f"{API}/users", headers=founder_headers, json={**MEMBER, "role": "member"}
    )
    assert created.status_code == 201, created.text
    return _login(client, MEMBER["email"], MEMBER["password"])


def _create_task(
    client: TestClient,
    headers: dict[str, str],
    *,
    input_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response = client.post(
        f"{API}/tasks",
        headers=headers,
        json={
            "title": "调研 AI 办公市场并准备内容方案",
            "description": "分析目标客户与内容方向，不进行外部发布。",
            "priority": 2,
            "input_data": input_data or {"region": "中国", "audience": "中小企业"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _usage_cost(response_json: dict[str, Any]) -> Decimal:
    return Decimal(str(response_json["model_call"]["cost_usd"]))


def test_organization_seed_is_idempotent(api_engine: Engine) -> None:
    with Session(api_engine) as session:
        first = seed_default_organization(session, model_name="deepseek-flash")
        session.commit()
        second = seed_default_organization(session, model_name="deepseek-flash")
        session.commit()
        assert first.total_departments == 11
        assert first.total_agents == 13
        assert first.created_departments == 11
        assert first.created_agents == 13
        assert second.created_departments == 0
        assert second.created_agents == 0
        assert second.general_manager_id == first.general_manager_id
        assert len(first.specialist_slugs) == 9
        assert (
            session.scalar(select(Agent).where(Agent.slug == GENERAL_MANAGER_SLUG)).name
            == "AI总经理"
        )


def test_model_calls_are_blocked_by_default_and_zero_budget(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client(
        [],
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
        deepseek_api_key=None,
    ) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "model_calls_disabled"
        assert provider.requests == []
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert current["status"] == "pending"
        assert current["model_call_count"] == 0
        assert Decimal(str(current["cost_spent_usd"])) == 0

    with _client(
        [],
        model_task_budget_usd=Decimal("0"),
    ) as (client, provider):
        headers = _login(client, FOUNDER["email"], FOUNDER["password"])
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "model_budget_exceeded"
        assert provider.requests == []
        assert current["status"] == "pending"


def test_plan_success_persists_subtasks_and_audit_usage(api_engine: Engine) -> None:
    organization = _seed(api_engine)
    provider_result = _result(PLAN_PAYLOAD)
    with _client([provider_result]) as (client, provider):
        founder, headers = _bootstrap(client)
        task = _create_task(client, headers)
        assert Decimal(str(task["cost_limit_usd"])) == Decimal("0.10")
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["plan"]["task_summary"] == PLAN_PAYLOAD["task_summary"]
        assert len(body["subtasks"]) == 2
        assert body["task"]["status"] == "assigned"
        assert body["task"]["assigned_agent_id"] == organization.general_manager_id
        assert body["task"]["model_call_count"] == 1
        assert Decimal(str(body["task"]["cost_spent_usd"])) == _usage_cost(body)
        assert body["model_call"]["call_number"] == 1
        assert body["model_call"]["currency"] == "USD"
        assert body["model_call"]["total_tokens"] == 1700
        assert body["task"]["extra_data"]["manager_plan"]["version"] == 1
        assert len(provider.requests) == 1
        assert "json" in provider.requests[0].messages[0].content.lower()
        assert "market_research" in provider.requests[0].messages[1].content
        assert "technology_automation" in provider.requests[0].messages[1].content

        subtasks = body["subtasks"]
        assert {item["status"] for item in subtasks} == {"assigned"}
        assert {item["parent_task_id"] for item in subtasks} == {task["id"]}
        assert {item["created_by_id"] for item in subtasks} == {founder["id"]}
        assert {item["title"] for item in subtasks} == {"整理市场概况", "设计内容主题"}
        assert all(item["assigned_agent_id"] for item in subtasks)
        assert all(Decimal(str(item["cost_limit_usd"])) == 0 for item in subtasks)

        with Session(api_engine) as session:
            agents = {agent.id: agent for agent in session.scalars(select(Agent)).all()}
            departments = {
                department.id: department
                for department in session.scalars(select(Department)).all()
            }
            assert len(session.scalars(select(ModelUsage)).all()) == 1
            usage = session.scalar(select(ModelUsage))
            assert usage is not None
            assert usage.provider == "fake-test"
            assert usage.success is True
            assert usage.total_tokens == 1700
            for item in subtasks:
                assert UUID(item["department_id"]) in departments
                assert UUID(item["assigned_agent_id"]) in agents
                assert agents[UUID(item["assigned_agent_id"])].agent_type == "department_head"

        logs = client.get(f"{API}/tasks/{task['id']}/logs", headers=headers).json()
        events = [item["event_type"] for item in logs["items"]]
        assert "manager.plan_started" in events
        assert "manager.plan_completed" in events
        assert logs["total"] == 3

        repeated = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert repeated.status_code == 409
        assert repeated.json()["detail"]["code"] == "manager_invalid_task_state"
        assert len(provider.requests) == 1


def test_invalid_plan_fails_without_children_and_retry_counts_toward_quota(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    bad_plan = copy.deepcopy(PLAN_PAYLOAD)
    bad_plan["subtasks"][0]["department_code"] = "finance"
    with _client([_result(bad_plan), _result(PLAN_PAYLOAD)]) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        first = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert first.status_code == 502
        assert first.json()["detail"]["code"] == "manager_output_invalid"
        failed = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert failed["status"] == "failed"
        assert failed["model_call_count"] == 1
        assert Decimal(str(failed["cost_spent_usd"])) > 0
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Task)) == 1
            usage = session.scalar(select(ModelUsage))
            assert usage is not None and usage.success is False
            assert session.scalar(select(func.count()).select_from(ErrorRecord)) == 1

        second = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert second.status_code == 200, second.text
        assert second.json()["model_call"]["call_number"] == 2
        assert second.json()["task"]["model_call_count"] == 2
        assert len(second.json()["subtasks"]) == 2
        assert len(provider.requests) == 2

        for child in second.json()["subtasks"]:
            completed = client.patch(
                f"{API}/tasks/{child['id']}",
                headers=headers,
                json={
                    "status": "completed",
                    "result_summary": "已完成",
                    "output_data": {"ok": True},
                },
            )
            assert completed.status_code == 200, completed.text
        blocked = client.post(f"{API}/manager/tasks/{task['id']}/summarize", headers=headers)
        assert blocked.status_code == 429
        assert blocked.json()["detail"]["code"] == "model_call_quota_exceeded"
        assert len(provider.requests) == 2


def test_provider_failure_is_logged_without_fake_cost(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([ModelProviderError("上游不可用", status_code=503, retryable=True)]) as (
        client,
        provider,
    ):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 502
        assert response.json()["detail"]["code"] == "model_call_failed"
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert current["status"] == "failed"
        assert current["model_call_count"] == 1
        assert Decimal(str(current["cost_spent_usd"])) == 0
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 0
            error_record = session.scalar(select(ErrorRecord))
            assert error_record is not None and error_record.error_type == "model_provider_error"
        assert len(provider.requests) == 1


def test_manager_only_allows_task_owner_or_privileged(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([_result(PLAN_PAYLOAD)]) as (client, provider):
        _, founder_headers = _bootstrap(client)
        member_headers = _create_member(client, founder_headers)
        founder_task = _create_task(client, founder_headers)
        denied = client.post(
            f"{API}/manager/tasks/{founder_task['id']}/plan", headers=member_headers
        )
        assert denied.status_code == 403
        assert denied.json()["detail"]["code"] == "manager_permission_denied"
        assert provider.requests == []

        member_task = _create_task(client, member_headers, input_data={"topic": "member"})
        allowed = client.post(
            f"{API}/manager/tasks/{member_task['id']}/plan", headers=member_headers
        )
        assert allowed.status_code == 200, allowed.text
        assert len(provider.requests) == 1
        assert client.post(f"{API}/manager/tasks/{member_task['id']}/plan").status_code == 401


def test_summary_requires_completed_children_and_persists_manager_summary(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client([_result(PLAN_PAYLOAD), _result(SUMMARY_PAYLOAD)]) as (
        client,
        provider,
    ):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        plan_response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert plan_response.status_code == 200, plan_response.text
        children = plan_response.json()["subtasks"]

        early = client.post(f"{API}/manager/tasks/{task['id']}/summarize", headers=headers)
        assert early.status_code == 409
        assert early.json()["detail"]["code"] == "manager_invalid_task_state"
        assert len(provider.requests) == 1

        for index, child in enumerate(children):
            completed = client.patch(
                f"{API}/tasks/{child['id']}",
                headers=headers,
                json={
                    "status": "completed",
                    "result_summary": f"子任务 {index + 1} 已完成",
                    "output_data": {"finding": f"结果 {index + 1}"},
                },
            )
            assert completed.status_code == 200, completed.text

        summary_response = client.post(
            f"{API}/manager/tasks/{task['id']}/summarize", headers=headers
        )
        assert summary_response.status_code == 200, summary_response.text
        body = summary_response.json()
        assert body["summary"]["executive_summary"] == SUMMARY_PAYLOAD["executive_summary"]
        assert body["summary"]["requires_human_approval"] is True
        assert body["task"]["status"] == "reviewing"
        assert body["task"]["model_call_count"] == 2
        assert body["task"]["result_summary"] == SUMMARY_PAYLOAD["executive_summary"]
        assert body["task"]["output_data"]["manager_summary"]["key_findings"]
        assert body["task"]["extra_data"]["manager_summary"]["child_task_numbers"]
        assert body["model_call"]["call_number"] == 2
        assert "子任务 1 已完成" in provider.requests[1].messages[1].content

        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 2
            stored = session.get(Task, task["id"])
            assert stored is not None
            assert stored.cost_spent_usd == Decimal(str(body["task"]["cost_spent_usd"]))
        logs = client.get(f"{API}/tasks/{task['id']}/logs", headers=headers).json()
        events = [item["event_type"] for item in logs["items"]]
        assert "manager.summary_started" in events
        assert "manager.summary_completed" in events
        again = client.post(f"{API}/manager/tasks/{task['id']}/summarize", headers=headers)
        assert again.status_code == 409
        assert len(provider.requests) == 2


def test_oversized_manager_input_is_rejected_without_model_call(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client([]) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers, input_data={"text": "x" * 13_000})
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "manager_input_too_large"
        assert provider.requests == []
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert current["status"] == "pending"


def test_missing_manager_agent_returns_configuration_error(api_engine: Engine) -> None:
    with _client([]) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "manager_not_configured"
        assert provider.requests == []


def test_daily_budget_denial_returns_429_without_provider_call(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([_result(PLAN_PAYLOAD)], model_daily_budget_cny=Decimal("0.001")) as (
        client,
        provider,
    ):
        _, headers = _bootstrap(client)
        task = _create_task(client, headers)
        response = client.post(f"{API}/manager/tasks/{task['id']}/plan", headers=headers)
        assert response.status_code == 429, response.text
        assert response.json()["detail"]["code"] == "daily_model_budget_exceeded"
        assert provider.requests == []
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert current["status"] == "pending"
        assert current["model_call_count"] == 0
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 0
            assert session.scalar(select(func.count()).select_from(ModelBudgetReservation)) == 0
