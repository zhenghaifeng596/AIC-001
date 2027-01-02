from __future__ import annotations

import hashlib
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
from ai_company.db.base import Base
from ai_company.db.models import Agent, Department, ErrorRecord, ModelUsage, Output, Project, Task
from ai_company.llm.base import ModelRequest, ModelResult, ModelUsageData
from ai_company.main import create_app
from ai_company.services.organization import seed_default_organization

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
    "email": "knowledge-agent-founder@example.com",
    "display_name": "知识库智能体测试创始人",
    "password": "KnowledgeAgentFounder123!",
}
MEMBER = {
    "email": "knowledge-agent-member@example.com",
    "display_name": "知识库智能体测试成员",
    "password": "KnowledgeAgentMember123!",
}
QUERY = "AIC-KB-AGENT-QUERY-20261231"
MEMBER_MARKER = "MEMBER-AUTHORIZED-CONTENT-MARKER"
FOUNDER_MARKER = "FOUNDER-RESTRICTED-CONTENT-MARKER"
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))

PLAN_PAYLOAD = {
    "task_summary": "使用授权知识背景完成市场研究任务规划。",
    "goal": "形成可验证的市场研究子任务。",
    "assumptions": ["只使用任务所有者可访问的知识文档。"],
    "constraints": ["不得引用未授权文档。"],
    "deliverables": ["市场研究结果"],
    "subtasks": [
        {
            "key": "market_brief",
            "title": "整理市场概况",
            "objective": "结合授权知识，形成待验证的市场假设。",
            "department_code": "market_research",
            "priority": 1,
            "expected_output": "市场研究摘要。",
            "acceptance_criteria": ["明确列出来源文档与待验证假设。"],
        }
    ],
}

MARKET_RESULT = {
    "summary": "基于授权知识形成的市场研究摘要。",
    "research_scope": "授权知识库覆盖的市场范围。",
    "target_segments": [
        {
            "name": "中小企业",
            "key_pain_points": ["重复办公流程"],
            "rationale": "来自授权知识内容。",
        }
    ],
    "research_questions": ["目标客户是谁？", "痛点是否高频？", "预算是否充足？"],
    "comparison_dimensions": ["场景", "价格", "交付方式"],
    "suggested_methods": ["桌面研究", "访谈验证"],
    "findings": [
        {
            "claim": "重复办公流程值得优先验证。",
            "evidence_status": "task_input",
            "validation_method": "与客户访谈核对",
        }
    ],
    "assumptions": ["授权知识内容可作为初始假设来源"],
    "limitations": ["尚未进行外部实时验证"],
    "next_steps": ["补充访谈", "核对来源文档"],
}

SUMMARY_PAYLOAD = {
    "executive_summary": "基于授权知识形成的子任务结果已完成汇总。",
    "key_findings": ["授权知识内容可作为初始假设来源。"],
    "deliverables": ["市场研究摘要"],
    "risks": ["尚未进行外部事实核查。"],
    "next_actions": ["由质量审核智能体审查后进入人工审批。"],
    "requires_human_approval": True,
}

QUALITY_PASS = {
    "verdict": "pass",
    "overall_score": 88,
    "dimensions": [
        {"name": "完整性", "score": 90, "comment": "覆盖了任务要求的内容。"},
        {"name": "一致性", "score": 86, "comment": "未引入上下文之外的事实。"},
        {"name": "合规性", "score": 88, "comment": "未发现对外发布或付费承诺。"},
    ],
    "blocking_issues": [],
    "improvement_suggestions": ["后续补充外部验证。"],
    "rationale": "结果可进入人工审批，但不是已批准发布。",
    "requires_human_approval": True,
}


def _result(payload: dict[str, Any], *, prompt: int = 1400, completion: int = 500) -> ModelResult:
    return ModelResult(
        content=json.dumps(payload, ensure_ascii=False),
        model="deepseek-flash",
        request_id="fake-knowledge-agent-request",
        usage=ModelUsageData(
            prompt_tokens=prompt,
            completion_tokens=completion,
            total_tokens=prompt + completion,
            cached_input_tokens=0,
        ),
        latency_ms=11,
        finish_reason="stop",
    )


class FakeProvider:
    provider_name = "fake-test"

    def __init__(self, results: list[ModelResult | Exception]) -> None:
        self._results = list(results)
        self.requests: list[ModelRequest] = []

    def push(self, result: ModelResult | Exception) -> None:
        self._results.append(result)

    def generate(self, request: ModelRequest) -> ModelResult:
        self.requests.append(request)
        if not self._results:
            raise AssertionError("测试替身没有更多预设响应")
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def _with_citations(
    payload: dict[str, Any],
    document_id: str,
    *,
    quote: str = MEMBER_MARKER,
) -> dict[str, Any]:
    return {
        **payload,
        "knowledge_citations": [{"document_id": document_id, "quote": quote}],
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
    _truncate_all(api_engine)
    try:
        yield
    finally:
        _truncate_all(api_engine)


def _truncate_all(engine: Engine) -> None:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))


def _settings() -> Settings:
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="knowledge-agent-test-jwt-secret-" + "a" * 40,
        deepseek_api_key=SecretStr("test-only-not-a-real-key"),
        deepseek_model="deepseek-flash",
        model_live_calls_enabled=True,
        model_task_budget_usd=Decimal("0.50"),
        manager_max_calls_per_task=2,
        manager_max_subtasks=6,
        manager_max_output_tokens=1200,
        manager_max_input_chars=12_000,
        manager_timeout_seconds=10,
        specialist_max_output_tokens=2000,
        specialist_max_input_chars=20_000,
    )


@contextmanager
def _client(
    results: list[ModelResult | Exception],
) -> Iterator[tuple[TestClient, FakeProvider]]:
    provider = FakeProvider(results)
    app = create_app(_settings(), model_provider=provider)
    with TestClient(app) as client:
        yield client, provider


def _seed(engine: Engine) -> None:
    with Session(engine) as session:
        seed_default_organization(session, model_name="deepseek-flash")
        session.commit()


def _bootstrap(client: TestClient) -> tuple[dict[str, Any], dict[str, str]]:
    response = client.post(f"{API}/auth/bootstrap", json=FOUNDER)
    assert response.status_code == 201, response.text
    login = client.post(
        f"{API}/auth/login",
        json={"email": FOUNDER["email"], "password": FOUNDER["password"]},
    )
    assert login.status_code == 200, login.text
    return response.json(), {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_member(
    client: TestClient,
    founder_headers: dict[str, str],
) -> tuple[dict[str, Any], dict[str, str]]:
    created = client.post(
        f"{API}/users",
        headers=founder_headers,
        json={**MEMBER, "role": "member"},
    )
    assert created.status_code == 201, created.text
    login = client.post(
        f"{API}/auth/login",
        json={"email": MEMBER["email"], "password": MEMBER["password"]},
    )
    assert login.status_code == 200, login.text
    return created.json(), {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_project(engine: Engine, name: str, owner_id: str) -> str:
    with Session(engine) as db:
        project = Project(name=name, owner_id=UUID(owner_id))
        db.add(project)
        db.commit()
        db.refresh(project)
        return str(project.id)


def _create_document(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    title: str,
    content: str,
) -> dict[str, Any]:
    response = client.post(
        f"{API}/knowledge/docs",
        headers=headers,
        json={
            "title": title,
            "content": content,
            "source_uri": f"doc://{title}",
            "project_id": project_id,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _org_ids(engine: Engine, department_code: str) -> tuple[str, str]:
    with Session(engine) as session:
        department = session.scalar(select(Department).where(Department.code == department_code))
        assert department is not None
        head = session.scalar(
            select(Agent).where(
                Agent.department_id == department.id,
                Agent.agent_type == "department_head",
            )
        )
        assert head is not None
        return str(department.id), str(head.id)


def _setup_knowledge_fixture(
    client: TestClient,
    engine: Engine,
) -> tuple[
    dict[str, Any],
    dict[str, str],
    dict[str, Any],
    dict[str, str],
    dict[str, Any],
    dict[str, Any],
]:
    _seed(engine)
    founder, founder_headers = _bootstrap(client)
    member, member_headers = _create_member(client, founder_headers)
    founder_project = _create_project(engine, "Founder KB Project", str(founder["id"]))
    member_project = _create_project(engine, "Member KB Project", str(member["id"]))
    founder_document = _create_document(
        client,
        founder_headers,
        founder_project,
        "AIC-KB-FOUNDER-DOC",
        f"{QUERY} {FOUNDER_MARKER} 仅创始人项目可读。",
    )
    member_document = _create_document(
        client,
        member_headers,
        member_project,
        "AIC-KB-MEMBER-DOC",
        f"{QUERY} {MEMBER_MARKER} 成员自有项目可读。",
    )
    return (
        founder,
        founder_headers,
        member,
        member_headers,
        founder_document,
        member_document,
    )


def test_manager_plan_uses_only_task_owner_authorized_knowledge(
    api_engine: Engine,
) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            founder_headers,
            _member,
            member_headers,
            founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(_result(_with_citations(PLAN_PAYLOAD, member_document["id"])))
        del founder_headers
        task_response = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "使用知识库进行任务规划",
                "description": "仅使用任务所有者可读的知识文档。",
                "input_data": {
                    "knowledge_query": QUERY,
                    "knowledge_limit": 2,
                },
            },
        )
        assert task_response.status_code == 201, task_response.text
        task = task_response.json()
        planned = client.post(
            f"{API}/manager/tasks/{task['id']}/plan",
            headers=member_headers,
        )
        assert planned.status_code == 200, planned.text
        body = planned.json()
        assert len(provider.requests) == 1
        prompt = "\n".join(message.content for message in provider.requests[0].messages)
        assert "<knowledge_context_json>" in prompt
        assert MEMBER_MARKER in prompt
        assert FOUNDER_MARKER not in prompt
        assert founder_document["id"] not in [
            citation["document_id"]
            for citation in body["task"]["output_data"]["knowledge_citations"]
        ]
        citations = body["task"]["output_data"]["knowledge_citations"]
        assert [citation["document_id"] for citation in citations] == [member_document["id"]]
        assert body["task"]["extra_data"]["manager_plan"]["knowledge_citations"] == citations
        assert all(
            subtask["input_data"]["knowledge_doc_ids"] == [member_document["id"]]
            for subtask in body["subtasks"]
        )
        model_citations = body["task"]["output_data"]["model_knowledge_citations"]
        assert len(model_citations) == 1
        assert model_citations[0]["document_id"] == member_document["id"]
        assert model_citations[0]["quote"] == MEMBER_MARKER
        assert model_citations[0]["verified_against"] == "provided_content_excerpt"
        assert (
            body["task"]["extra_data"]["manager_plan"]["model_knowledge_citations"]
            == model_citations
        )
        logs = client.get(f"{API}/tasks/{task['id']}/logs", headers=member_headers)
        assert logs.status_code == 200, logs.text
        attached = [
            item
            for item in logs.json()["items"]
            if item["event_type"] == "knowledge.context_attached"
        ]
        assert len(attached) == 1
        assert attached[0]["details"]["surface"] == "manager_plan"
        assert attached[0]["details"]["document_count"] == 1
        verified = [
            item
            for item in logs.json()["items"]
            if item["event_type"] == "knowledge.model_citations_verified"
        ]
        assert len(verified) == 1
        assert verified[0]["details"]["surface"] == "manager_plan"
        assert verified[0]["details"]["citation_count"] == 1


def test_specialist_run_uses_authorized_knowledge_and_records_citations(
    api_engine: Engine,
) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(_result(_with_citations(MARKET_RESULT, member_document["id"])))
        department_id, head_id = _org_ids(api_engine, "market_research")
        created = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "使用授权知识执行专业任务",
                "description": "只引用任务所有者可访问的知识文档。",
                "department_id": department_id,
                "input_data": {
                    "knowledge_doc_ids": [
                        member_document["id"],
                        founder_document["id"],
                    ],
                },
            },
        )
        assert created.status_code == 201, created.text
        task = created.json()
        patched = client.patch(
            f"{API}/tasks/{task['id']}",
            headers=member_headers,
            json={"status": "assigned", "assigned_agent_id": head_id},
        )
        assert patched.status_code == 200, patched.text
        run = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert run.status_code == 200, run.text
        body = run.json()
        assert body["result"] == MARKET_RESULT
        assert body["task"]["status"] == "completed"
        assert len(provider.requests) == 1
        prompt = "\n".join(message.content for message in provider.requests[0].messages)
        assert "<knowledge_context_json>" in prompt
        assert MEMBER_MARKER in prompt
        assert FOUNDER_MARKER not in prompt
        citations = body["task"]["output_data"]["knowledge_citations"]
        assert [citation["document_id"] for citation in citations] == [member_document["id"]]
        model_citations = body["task"]["output_data"]["model_knowledge_citations"]
        assert len(model_citations) == 1
        assert model_citations[0]["document_id"] == member_document["id"]
        assert model_citations[0]["quote"] == MEMBER_MARKER
        assert (
            body["task"]["extra_data"]["specialist_run"]["model_knowledge_citations"]
            == model_citations
        )
        assert body["output"]["extra_data"]["model_knowledge_citations"] == model_citations
        assert body["result"] == MARKET_RESULT
        assert body["task"]["output_data"]["specialist_output"] == MARKET_RESULT
        logs = client.get(f"{API}/tasks/{task['id']}/logs", headers=member_headers)
        assert logs.status_code == 200, logs.text
        attached = [
            item
            for item in logs.json()["items"]
            if item["event_type"] == "knowledge.context_attached"
        ]
        assert len(attached) == 1
        assert attached[0]["details"]["surface"] == "specialist_run"
        verified = [
            item
            for item in logs.json()["items"]
            if item["event_type"] == "knowledge.model_citations_verified"
        ]
        assert len(verified) == 1
        assert verified[0]["details"]["surface"] == "specialist_run"


def test_full_manager_summary_and_quality_flow_uses_authorized_knowledge(
    api_engine: Engine,
) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            _founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(_result(_with_citations(PLAN_PAYLOAD, member_document["id"])))
        provider.push(_result(_with_citations(MARKET_RESULT, member_document["id"])))
        provider.push(_result(_with_citations(SUMMARY_PAYLOAD, member_document["id"])))
        provider.push(_result(_with_citations(QUALITY_PASS, member_document["id"])))
        created = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "知识库全链路任务",
                "description": "从规划到质量审核均使用任务所有者可读的知识。",
                "input_data": {"knowledge_query": QUERY, "knowledge_limit": 2},
            },
        )
        assert created.status_code == 201, created.text
        root = created.json()
        planned = client.post(
            f"{API}/manager/tasks/{root['id']}/plan",
            headers=member_headers,
        )
        assert planned.status_code == 200, planned.text
        children = planned.json()["subtasks"]
        assert len(children) == 1
        child = children[0]
        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=member_headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text
        specialist = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert specialist.status_code == 200, specialist.text
        summary = client.post(
            f"{API}/manager/tasks/{root['id']}/summarize",
            headers=member_headers,
        )
        assert summary.status_code == 200, summary.text
        quality = client.post(
            f"{API}/quality/tasks/{root['id']}/review",
            headers=member_headers,
        )
        assert quality.status_code == 200, quality.text
        quality_body = quality.json()
        assert quality_body["review"] == QUALITY_PASS
        assert quality_body["task"]["status"] == "awaiting_approval"
        assert len(provider.requests) == 4
        for request in provider.requests:
            prompt = "\n".join(message.content for message in request.messages)
            assert "<knowledge_context_json>" in prompt
            assert MEMBER_MARKER in prompt
            assert FOUNDER_MARKER not in prompt
        assert [
            citation["document_id"]
            for citation in quality_body["task"]["extra_data"]["manager_summary"][
                "knowledge_citations"
            ]
        ] == [member_document["id"]]
        for surface in ("manager_plan", "manager_summary", "quality_review"):
            model_citations = quality_body["task"]["extra_data"][surface][
                "model_knowledge_citations"
            ]
            assert len(model_citations) == 1
            assert model_citations[0]["document_id"] == member_document["id"]
            assert model_citations[0]["quote"] == MEMBER_MARKER
        assert (
            quality_body["task"]["output_data"]["model_knowledge_citations"][0]["document_id"]
            == member_document["id"]
        )
        child_row = client.get(f"{API}/tasks/{child['id']}", headers=member_headers)
        assert child_row.status_code == 200, child_row.text
        assert (
            child_row.json()["extra_data"]["specialist_run"]["model_knowledge_citations"][0][
                "quote"
            ]
            == MEMBER_MARKER
        )
        assert [
            citation["document_id"]
            for citation in quality_body["task"]["extra_data"]["quality_review"][
                "knowledge_citations"
            ]
        ] == [member_document["id"]]
        assert [
            citation["document_id"]
            for citation in quality_body["task"]["output_data"]["knowledge_citations"]
        ] == [member_document["id"]]
        root_logs = client.get(f"{API}/tasks/{root['id']}/logs", headers=member_headers)
        assert root_logs.status_code == 200, root_logs.text
        surfaces = {
            item["details"].get("surface")
            for item in root_logs.json()["items"]
            if item["event_type"] == "knowledge.context_attached"
        }
        assert {"manager_plan", "manager_summary", "quality_review"} <= surfaces
        child_logs = client.get(f"{API}/tasks/{child['id']}/logs", headers=member_headers)
        assert child_logs.status_code == 200, child_logs.text
        child_surfaces = {
            item["details"].get("surface")
            for item in child_logs.json()["items"]
            if item["event_type"] == "knowledge.context_attached"
        }
        assert "specialist_run" in child_surfaces
        verified_surfaces = {
            item["details"].get("surface")
            for item in root_logs.json()["items"]
            if item["event_type"] == "knowledge.model_citations_verified"
        }
        assert {"manager_plan", "manager_summary", "quality_review"} <= verified_surfaces


def test_manager_plan_rejects_unverifiable_model_citation(api_engine: Engine) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            _founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(
            _result(
                _with_citations(
                    PLAN_PAYLOAD,
                    member_document["id"],
                    quote="这是模型改写后不在授权原文中的引用",
                )
            )
        )
        provider.push(_result(_with_citations(PLAN_PAYLOAD, member_document["id"])))
        task = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "引用校验失败后可重试",
                "description": "模型必须逐字引用授权知识。",
                "input_data": {"knowledge_query": QUERY, "knowledge_limit": 2},
            },
        ).json()
        failed = client.post(
            f"{API}/manager/tasks/{task['id']}/plan",
            headers=member_headers,
        )
        assert failed.status_code == 502, failed.text
        assert failed.json()["detail"]["code"] == "manager_output_invalid"
        assert "知识引用" in failed.json()["detail"]["message"]
        current = client.get(f"{API}/tasks/{task['id']}", headers=member_headers).json()
        assert current["status"] == "failed"
        assert current["model_call_count"] == 1
        assert "manager_plan" not in current["extra_data"]
        assert "model_knowledge_citations" not in current["output_data"]
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Task)) == 1
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 1 and usage[0].success is False
            error = session.scalar(select(ErrorRecord))
            assert error is not None and error.error_type == "manager_output_invalid"
            assert "知识引用" in error.message

        retried = client.post(
            f"{API}/manager/tasks/{task['id']}/plan",
            headers=member_headers,
        )
        assert retried.status_code == 200, retried.text
        body = retried.json()
        assert body["model_call"]["call_number"] == 2
        assert body["task"]["output_data"]["model_knowledge_citations"][0]["quote"] == MEMBER_MARKER


def test_specialist_run_rejects_unverifiable_model_citation(api_engine: Engine) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            _founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(
            _result(
                _with_citations(
                    MARKET_RESULT,
                    member_document["id"],
                    quote="未在授权知识正文中出现的虚构引用",
                )
            )
        )
        provider.push(_result(_with_citations(MARKET_RESULT, member_document["id"])))
        department_id, head_id = _org_ids(api_engine, "market_research")
        created = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "专业智能体引用校验失败后可重试",
                "description": "只引用任务所有者授权文档。",
                "department_id": department_id,
                "input_data": {"knowledge_doc_ids": [member_document["id"]]},
            },
        )
        assert created.status_code == 201, created.text
        task = created.json()
        patched = client.patch(
            f"{API}/tasks/{task['id']}",
            headers=member_headers,
            json={"status": "assigned", "assigned_agent_id": head_id},
        )
        assert patched.status_code == 200, patched.text
        failed = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert failed.status_code == 502, failed.text
        assert failed.json()["detail"]["code"] == "specialist_output_invalid"
        assert "知识引用" in failed.json()["detail"]["message"]
        current = client.get(f"{API}/tasks/{task['id']}", headers=member_headers).json()
        assert current["status"] == "failed"
        assert "specialist_output" not in current["output_data"]
        assert current["extra_data"]["specialist_run"]["status"] == "failed"
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 0
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 1 and usage[0].success is False
            error = session.scalar(select(ErrorRecord))
            assert error is not None and error.error_type == "specialist_output_invalid"
            assert "知识引用" in error.message

        retried = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert retried.status_code == 200, retried.text
        body = retried.json()
        assert body["model_call"]["call_number"] == 2
        assert body["task"]["output_data"]["model_knowledge_citations"][0]["quote"] == MEMBER_MARKER


def test_manager_summary_rejects_unverifiable_model_citation(api_engine: Engine) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            _founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(_result(_with_citations(PLAN_PAYLOAD, member_document["id"])))
        provider.push(_result(_with_citations(MARKET_RESULT, member_document["id"])))
        provider.push(
            _result(
                _with_citations(
                    SUMMARY_PAYLOAD,
                    member_document["id"],
                    quote="汇总中虚构且不在授权原文中的引用",
                )
            )
        )
        root = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "汇总引用校验失败",
                "description": "汇总阶段也必须逐字引用授权知识。",
                "input_data": {"knowledge_query": QUERY, "knowledge_limit": 2},
            },
        ).json()
        planned = client.post(
            f"{API}/manager/tasks/{root['id']}/plan",
            headers=member_headers,
        )
        assert planned.status_code == 200, planned.text
        child = planned.json()["subtasks"][0]
        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=member_headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text
        specialist = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert specialist.status_code == 200, specialist.text
        failed = client.post(
            f"{API}/manager/tasks/{root['id']}/summarize",
            headers=member_headers,
        )
        assert failed.status_code == 502, failed.text
        assert failed.json()["detail"]["code"] == "manager_output_invalid"
        assert "知识引用" in failed.json()["detail"]["message"]
        current = client.get(f"{API}/tasks/{root['id']}", headers=member_headers).json()
        assert current["status"] == "failed"
        assert "manager_summary" not in current["extra_data"]
        # The last successful stage's verified citations are retained, not replaced.
        assert current["output_data"]["model_knowledge_citations"][0]["quote"] == MEMBER_MARKER
        with Session(api_engine) as session:
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 3
            assert sum(item.success for item in usage) == 2
            errors = list(session.scalars(select(ErrorRecord)).all())
            assert len(errors) == 1
            assert errors[0].error_type == "manager_output_invalid"
            assert "知识引用" in errors[0].message


def test_quality_review_rejects_unverifiable_model_citation(api_engine: Engine) -> None:
    with _client([]) as (client, provider):
        (
            _founder,
            _founder_headers,
            _member,
            member_headers,
            _founder_document,
            member_document,
        ) = _setup_knowledge_fixture(client, api_engine)
        provider.push(_result(_with_citations(PLAN_PAYLOAD, member_document["id"])))
        provider.push(_result(_with_citations(MARKET_RESULT, member_document["id"])))
        provider.push(_result(_with_citations(SUMMARY_PAYLOAD, member_document["id"])))
        provider.push(
            _result(
                _with_citations(
                    QUALITY_PASS,
                    member_document["id"],
                    quote="质量审核结论中虚构且不在原文中的引用",
                )
            )
        )
        root = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "质量审核引用校验失败",
                "description": "质量审核也必须逐字引用授权知识。",
                "input_data": {"knowledge_query": QUERY, "knowledge_limit": 2},
            },
        ).json()
        planned = client.post(
            f"{API}/manager/tasks/{root['id']}/plan",
            headers=member_headers,
        )
        assert planned.status_code == 200, planned.text
        child = planned.json()["subtasks"][0]
        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=member_headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text
        specialist = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert specialist.status_code == 200, specialist.text
        summary = client.post(
            f"{API}/manager/tasks/{root['id']}/summarize",
            headers=member_headers,
        )
        assert summary.status_code == 200, summary.text
        failed = client.post(
            f"{API}/quality/tasks/{root['id']}/review",
            headers=member_headers,
        )
        assert failed.status_code == 502, failed.text
        assert failed.json()["detail"]["code"] == "quality_review_output_invalid"
        assert "知识引用" in failed.json()["detail"]["message"]
        current = client.get(f"{API}/tasks/{root['id']}", headers=member_headers).json()
        assert current["status"] == "failed"
        assert "quality_review" not in current["output_data"]
        assert current["extra_data"]["quality_review"]["status"] == "failed"
        assert "model_knowledge_citations" not in current["extra_data"]["quality_review"]
        with Session(api_engine) as session:
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 4
            assert sum(item.success for item in usage) == 3
            errors = list(session.scalars(select(ErrorRecord)).all())
            assert len(errors) == 1
            assert errors[0].error_type == "quality_review_output_invalid"
            assert "知识引用" in errors[0].message


def test_uploaded_file_flows_to_search_and_cited_agent_chain(api_engine: Engine) -> None:
    marker = "S4-UPLOAD-TO-CITATION-E2E-20270102"
    content = f"{marker} 上传文件正文，联合检索与模型引用验证。"
    with _client([]) as (client, provider):
        _seed(api_engine)
        _founder, founder_headers = _bootstrap(client)
        _member, member_headers = _create_member(client, founder_headers)
        uploaded = client.post(
            f"{API}/knowledge/docs/upload",
            headers=founder_headers,
            files={"file": ("s4-e2e.txt", content.encode("utf-8"), "text/plain")},
            data={"title": "S4 E2E 上传知识", "tags": ["e2e", "upload"]},
        )
        assert uploaded.status_code == 201, uploaded.text
        document = uploaded.json()
        assert document["content"] == content
        assert document["source_uri"] == (
            "upload://sha256/" + hashlib.sha256(content.encode("utf-8")).hexdigest()
        )
        assert "s4-e2e.txt" not in document["source_uri"]

        search = client.get(
            f"{API}/knowledge/search",
            headers=member_headers,
            params={"q": marker},
        )
        assert search.status_code == 200, search.text
        assert search.json()["total"] == 1
        assert search.json()["items"][0]["id"] == document["id"]

        provider.push(_result(_with_citations(PLAN_PAYLOAD, document["id"], quote=marker)))
        provider.push(_result(_with_citations(MARKET_RESULT, document["id"], quote=marker)))
        provider.push(_result(_with_citations(SUMMARY_PAYLOAD, document["id"], quote=marker)))
        provider.push(_result(_with_citations(QUALITY_PASS, document["id"], quote=marker)))

        created = client.post(
            f"{API}/tasks",
            headers=member_headers,
            json={
                "title": "上传文件经检索进入四阶段引用链路",
                "description": "验证上传、检索、经理规划/汇总、专业执行和质量审核引用。",
                "input_data": {"knowledge_query": marker, "knowledge_limit": 1},
            },
        )
        assert created.status_code == 201, created.text
        root = created.json()
        planned = client.post(
            f"{API}/manager/tasks/{root['id']}/plan",
            headers=member_headers,
        )
        assert planned.status_code == 200, planned.text
        child = planned.json()["subtasks"][0]
        assert child["input_data"]["knowledge_doc_ids"] == [document["id"]]
        budget = client.patch(
            f"{API}/tasks/{child['id']}",
            headers=member_headers,
            json={"cost_limit_usd": "0.10"},
        )
        assert budget.status_code == 200, budget.text
        specialist = client.post(
            f"{API}/specialists/tasks/{child['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert specialist.status_code == 200, specialist.text
        summary = client.post(
            f"{API}/manager/tasks/{root['id']}/summarize",
            headers=member_headers,
        )
        assert summary.status_code == 200, summary.text
        quality = client.post(
            f"{API}/quality/tasks/{root['id']}/review",
            headers=member_headers,
        )
        assert quality.status_code == 200, quality.text
        quality_body = quality.json()
        assert quality_body["task"]["status"] == "awaiting_approval"
        for surface in ("manager_plan", "manager_summary", "quality_review"):
            citations = quality_body["task"]["extra_data"][surface]["model_knowledge_citations"]
            assert len(citations) == 1
            assert citations[0]["document_id"] == document["id"]
            assert citations[0]["quote"] == marker
        child_row = client.get(f"{API}/tasks/{child['id']}", headers=member_headers)
        assert child_row.status_code == 200, child_row.text
        child_citations = child_row.json()["extra_data"]["specialist_run"][
            "model_knowledge_citations"
        ]
        assert child_citations[0]["document_id"] == document["id"]
        assert child_citations[0]["quote"] == marker
        root_logs = client.get(f"{API}/tasks/{root['id']}/logs", headers=member_headers)
        assert root_logs.status_code == 200, root_logs.text
        root_surfaces = {
            item["details"].get("surface")
            for item in root_logs.json()["items"]
            if item["event_type"] == "knowledge.model_citations_verified"
        }
        assert {"manager_plan", "manager_summary", "quality_review"} <= root_surfaces
        child_logs = client.get(f"{API}/tasks/{child['id']}/logs", headers=member_headers)
        assert child_logs.status_code == 200, child_logs.text
        child_surfaces = {
            item["details"].get("surface")
            for item in child_logs.json()["items"]
            if item["event_type"] == "knowledge.model_citations_verified"
        }
        assert "specialist_run" in child_surfaces
