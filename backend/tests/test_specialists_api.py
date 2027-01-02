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
from ai_company.db.models import (
    Agent,
    Department,
    ErrorRecord,
    ModelBudgetReservation,
    ModelUsage,
    Output,
    Task,
)
from ai_company.llm.base import (
    ModelRequest,
    ModelResult,
    ModelUsageData,
)
from ai_company.main import create_app
from ai_company.services.organization import seed_default_organization
from ai_company.services.specialist_catalog import SPECIALIST_DEFINITIONS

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
    "email": "specialist-founder@example.com",
    "display_name": "专业智能体测试创始人",
    "password": "SpecialistFounder123!",
}
MEMBER = {
    "email": "specialist-member@example.com",
    "display_name": "专业智能体测试成员",
    "password": "SpecialistMember123!",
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

MARKET_RESULT = {
    "summary": "聚焦中小企业办公场景，以可验证假设组织市场研究。",
    "research_scope": "中国大陆中小企业 AI 办公助手的早期验证范围。",
    "target_segments": [
        {
            "name": "中小企业行政负责人",
            "key_pain_points": ["重复办公流程", "文档整理耗时"],
            "rationale": "来自任务输入中的目标人群描述，需验证。",
        }
    ],
    "research_questions": ["谁最先采用？", "痛点是否高频？", "愿意为何付费？"],
    "comparison_dimensions": ["功能覆盖", "定价模式", "目标客群"],
    "suggested_methods": ["公开资料桌面研究", "访谈验证"],
    "findings": [
        {
            "claim": "文档整理可能是优先验证的办公痛点。",
            "evidence_status": "assumption",
            "validation_method": "访谈与工作流程观察",
        }
    ],
    "assumptions": ["目标客群聚焦中国大陆中小企业"],
    "limitations": ["未获取外部实时数据，结论均为待验证假设"],
    "next_steps": ["明确访谈样本", "列出竞品验证清单"],
}

CONTENT_RESULT = {
    "summary": "面向中小企业行政负责人的内容策划框架，以办公室效率为主题。",
    "audience": "中国大陆中小企业行政负责人",
    "core_message": "用可验证的工作流程改进建议帮助团队减少重复工作。",
    "content_pillars": [
        {
            "name": "办公效率实践",
            "objective": "围绕文档整理与流程协作提供可讨论的话题。",
            "example_topics": ["入门检查清单", "一周整理流程"],
        }
    ],
    "channel_hypotheses": [
        {"channel": "专业社群", "hypothesis": "知识型内容可能适合圈层传播，需验证。"}
    ],
    "content_sequence": [
        {
            "order": 1,
            "title": "一份可操作的办公整理清单",
            "format": "图文清单",
            "key_message": "从高频文档整理任务开始验证。",
        }
    ],
    "call_to_action": "留言分享最耗时的办公流程，供后续验证。",
    "success_metrics": ["有效评论数量", "清单保存次数"],
    "assumptions": ["受众愿意分享工作流程"],
    "limitations": ["平台、触达和效果指标均为待验证假设"],
}

COPY_RESULT = {
    "summary": "面向行政负责人的待审阅中文文案草稿。",
    "angle": "从重复办公流程的负担切入。",
    "audience": "中国大陆中小企业行政负责人",
    "headline": "把重复办公工作整理成可验证的第一步",
    "body": "如果文档整理和流程协作每天占用团队时间，先把最常重复的步骤列出来。"
    "这份清单帮助团队讨论从哪里开始验证改进。",
    "call_to_action": "留言写下最想优化的办公流程。",
    "tone": "清晰、审慎、不夸大",
    "variants": [
        {
            "headline": "先找出最重复的办公事项",
            "body": "从一份工作流程清单开始，与团队一起验证可以改进的环节。",
        }
    ],
    "claims_to_verify": ["效率提升幅度需要实际验证"],
    "compliance_notes": ["不声称已获得客户案例或效果数据", "待人工审批后才能发布"],
}

IMAGE_VIDEO_RESULT = {
    "summary": "面向行政负责人的办公效率主题视觉制作包，未实际渲染媒体文件。",
    "concept": "把重复办公流程整理成一条可讨论的清晰路径。",
    "visual_style": "简洁的办公桌面场景，低饱和蓝色和中性色。",
    "image_prompts": [
        {
            "purpose": "封面主视觉",
            "prompt": "中国中小企业办公室，桌面有整齐的文档和笔记本，清晰自然光，无品牌标识",
            "negative_prompt": "虚假数据图表、客户案例、品牌标志、文字乱码",
            "aspect_ratio": "16:9",
        }
    ],
    "storyboard": [
        {
            "scene_number": 1,
            "shot": "中景",
            "visual": "桌面上的待整理文档与企业员工的手",
            "narration": "先找出每天最重复的办公事项。",
            "duration_seconds": 6,
        }
    ],
    "video_script": "开场展示重复办公事项，随后邀请观众列出待验证的改进步骤。",
    "music_mood": "轻快、克制的背景音乐",
    "production_notes": ["正式制作前需确认图片与视频模型授权", "不得使用未授权素材"],
    "assumptions": ["受众对办公效率主题感兴趣"],
    "limitations": ["当前仅提供文本制作包，未生成实际图片或视频文件"],
}

TECH_PLAN_RESULT = {
    "summary": "设计一套只做规划、不部署的技术验证方案。",
    "technical_goal": "为 AI 办公助手规划数据记录、评估样例和工具准备方式。",
    "constraints": ["不部署真实系统、不采购、不处理真实敏感数据"],
    "assumptions": ["仅使用脱敏的小规模样例进行验证"],
    "solution_components": [
        {
            "name": "评估数据与任务编排接口",
            "purpose": "记录验证输入与结构化结果以便人工复核。",
            "inputs": ["脱敏任务描述"],
            "outputs": ["结构化评估记录"],
            "dependencies": ["现有 FastAPI 任务接口"],
        }
    ],
    "data_and_tool_plan": [
        {
            "item": "脱敏评估样例集",
            "purpose": "验证结构化输出是否稳定。",
            "options": ["人工构造少量样例", "先使用任务输入内的合成样例"],
            "needs_human_approval": True,
        }
    ],
    "implementation_steps": [
        {
            "order": 1,
            "action": "先定义评估字段与人工核对流程，不连接外部系统。",
            "deliverable": "评估字段与核对流程草案",
            "acceptance_criteria": ["每项评估样例可由人工追溯"],
        }
    ],
    "risks": [
        {
            "risk": "样例中可能混入真实敏感数据。",
            "mitigation": "仅使用脱敏样例并先进行人工确认。",
        }
    ],
    "security_compliance_notes": ["不访问真实业务系统", "不存放凭据"],
    "out_of_scope": ["部署、采购、对外发布、实际系统集成"],
    "limitations": ["没有验证真实系统性能或外部数据质量"],
    "next_steps": ["人工确认样例与工具范围后再进入实施评估"],
}

AUTOMATION_RESULT = {
    "summary": "设计一个仅处于方案阶段、人工审批后才可执行的自动化流程。",
    "process_name": "任务规划与人工复核准备",
    "trigger": {
        "trigger_type": "manual",
        "description": "用户人工发起并确认任务范围后触发。",
        "preconditions": ["任务文本已明确", "任务尚未对外发布"],
    },
    "steps": [
        {
            "order": 1,
            "name": "生成任务输入摘要",
            "system": "AI-COMPANY API",
            "action": "读取任务信息并生成只读摘要，等待人工复核。",
            "inputs": ["任务编号", "任务标题"],
            "outputs": ["只读任务摘要"],
            "idempotency_key": "task_id + version",
            "on_failure": "停止流程并记录错误",
        }
    ],
    "approval_gates": ["任何对外发送或写入业务系统之前必须人工批准"],
    "retry_policy": {
        "max_retries": 2,
        "timeout_seconds": 60,
        "stop_on_failure": True,
        "alert_on_failure": True,
    },
    "guardrails": ["不得自动发布", "不得超过重试与超时上限", "不得绕过人工审批"],
    "error_handling": ["失败时停止并记录，交人工决定后续动作"],
    "assumptions": ["n8n 配置尚未接入，本阶段只做设计"],
    "limitations": ["没有实际连接外部系统或配置 n8n"],
    "next_steps": ["人工审核方案后，再在阶段6 评估是否配置工作流"],
}

QUALITY_PASS = {
    "verdict": "pass",
    "overall_score": 88,
    "dimensions": [
        {"name": "完整性", "score": 90, "comment": "子任务覆盖了计划中的两类工作。"},
        {"name": "一致性", "score": 86, "comment": "汇总没有加入未提供的市场结论。"},
        {"name": "合规性", "score": 88, "comment": "未发现对外发布或付费操作的承诺。"},
    ],
    "blocking_issues": [],
    "improvement_suggestions": ["后续补充外部资料来源后再验证市场结论。"],
    "rationale": "当前结果达到进入人工审批的条件，但仍不是已批准发布。",
    "requires_human_approval": True,
}

QUALITY_FAIL = {
    "verdict": "needs_revision",
    "overall_score": 58,
    "dimensions": [
        {"name": "完整性", "score": 70, "comment": "部分验收标准缺少证据。"},
        {"name": "一致性", "score": 60, "comment": "结论未充分标注为假设。"},
        {"name": "合规性", "score": 55, "comment": "需要补充核查说明。"},
    ],
    "blocking_issues": ["交付物缺少数据真实性核查说明。"],
    "improvement_suggestions": ["补充来源类型与待验证标注。"],
    "rationale": "存在阻断问题，不能进入人工批准阶段。",
    "requires_human_approval": True,
}

PLAN_PAYLOAD = {
    "task_summary": "为 AI 办公产品准备市场调研与内容策划。",
    "goal": "形成可审核的市场研究摘要和内容主题框架。",
    "assumptions": ["只基于任务背景，不编造市场数据。"],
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
    "executive_summary": "子任务均已完成，可进入质量审核。",
    "key_findings": ["形成两个待审核的草案。"],
    "deliverables": ["市场调研摘要", "内容主题框架"],
    "risks": ["尚未进行外部事实核查。"],
    "next_actions": ["由质量审核智能体审查后再进入人工审批。"],
    "requires_human_approval": True,
}


def _result(
    payload: dict[str, Any],
    *,
    prompt: int = 1400,
    completion: int = 700,
) -> ModelResult:
    return ModelResult(
        content=json.dumps(payload, ensure_ascii=False),
        model="deepseek-flash",
        request_id="fake-specialist-request",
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
        "jwt_secret": "specialist-test-jwt-secret-" + "s" * 40,
        "deepseek_api_key": SecretStr("test-only-not-a-real-key"),
        "deepseek_model": "deepseek-flash",
        "model_live_calls_enabled": True,
        "model_task_budget_usd": Decimal("0.10"),
        "specialist_max_output_tokens": 2000,
        "specialist_max_input_chars": 20_000,
        "manager_max_calls_per_task": 2,
        "manager_max_output_tokens": 1200,
        "manager_max_input_chars": 12_000,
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


def _login_founder(client: TestClient) -> dict[str, str]:
    response = client.post(
        f"{API}/auth/login",
        json={"email": FOUNDER["email"], "password": FOUNDER["password"]},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_member(client: TestClient, founder_headers: dict[str, str]) -> dict[str, str]:
    created = client.post(
        f"{API}/users", headers=founder_headers, json={**MEMBER, "role": "member"}
    )
    assert created.status_code == 201, created.text
    login = client.post(
        f"{API}/auth/login",
        json={"email": MEMBER["email"], "password": MEMBER["password"]},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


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


def _create_assigned_task(
    client: TestClient,
    headers: dict[str, str],
    engine: Engine,
    department_code: str,
    *,
    input_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    department_id, head_id = _org_ids(engine, department_code)
    created = client.post(
        f"{API}/tasks",
        headers=headers,
        json={
            "title": "调研中小企业 AI 办公助手市场",
            "description": "输出待验证的市场研究问题、客群假设与验证路径。",
            "department_id": department_id,
            "priority": 2,
            "input_data": input_data or {"region": "中国大陆", "audience": "中小企业"},
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    patched = client.patch(
        f"{API}/tasks/{task['id']}",
        headers=headers,
        json={"status": "assigned", "assigned_agent_id": head_id},
    )
    assert patched.status_code == 200, patched.text
    return patched.json()


def test_specialist_catalog_seed_has_professional_roles(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client() as (client, _):
        _, headers = _bootstrap(client)
        catalog = client.get(f"{API}/specialists/catalog", headers=headers)
        assert catalog.status_code == 200
        items = catalog.json()["items"]
        assert {item["slug"] for item in items} == {
            definition.slug for definition in SPECIALIST_DEFINITIONS
        }
        assert {item["kind"] for item in items} == {
            "market_research",
            "content_planning",
            "copywriting",
            "image_video",
            "technology_planning",
            "automation_engineering",
            "technology_implementation",
            "technology_qa",
            "quality_review",
        }
        assert all(item["output_type"] for item in items)
        assert len(items) == 9


def test_market_specialist_success_persists_output_usage_and_audit(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client([_result(MARKET_RESULT)]) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_assigned_task(client, headers, api_engine, "market_research")
        response = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["result"] == MARKET_RESULT
        assert body["specialist"]["slug"] == "specialist-market-research"
        assert body["task"]["status"] == "completed"
        assert body["task"]["model_call_count"] == 1
        assert body["task"]["result_summary"] == MARKET_RESULT["summary"]
        assert body["task"]["extra_data"]["specialist_run"]["status"] == "completed"
        assert Decimal(str(body["task"]["cost_spent_usd"])) == Decimal(
            str(body["model_call"]["cost_usd"])
        )
        output = body["output"]
        assert output["output_type"] == "market_research_report"
        assert output["is_final"] is False
        assert output["version"] == 1
        assert output["mime_type"] == "application/json"
        assert json.loads(output["content"]) == MARKET_RESULT
        assert (
            output["checksum_sha256"]
            == hashlib.sha256(output["content"].encode("utf-8")).hexdigest()
        )
        assert output["size_bytes"] == len(output["content"].encode("utf-8"))
        assert len(provider.requests) == 1
        assert "json" in provider.requests[0].messages[0].content.lower()
        assert len(provider.requests[0].messages[0].content) < 20_000

        with Session(api_engine) as session:
            outputs = list(session.scalars(select(Output)).all())
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(outputs) == 1 and outputs[0].is_final is False
            assert len(usage) == 1 and usage[0].success is True
            assert usage[0].provider == "fake-test"
            assert usage[0].total_tokens == 2100
            assert session.scalar(select(func.count()).select_from(ErrorRecord)) == 0
            stored = session.get(Task, UUID(task["id"]))
            assert stored is not None
            assert stored.status.value == "completed"

        logs = client.get(f"{API}/tasks/{task['id']}/logs", headers=headers).json()
        events = [item["event_type"] for item in logs["items"]]
        assert "specialist.run_started" in events
        assert "specialist.run_completed" in events
        repeated = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert repeated.status_code == 409
        assert repeated.json()["detail"]["code"] == "specialist_invalid_task_state"
        assert len(provider.requests) == 1


def test_content_copy_and_media_specialists_validate_their_schemas(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    cases = [
        (
            "specialist-content-planning",
            CONTENT_RESULT,
            "content_plan",
        ),
        ("specialist-copywriting", COPY_RESULT, "copywriting_deliverable"),
        ("specialist-image-video", IMAGE_VIDEO_RESULT, "media_production_pack"),
    ]
    with _client([_result(payload) for _, payload, _ in cases]) as (client, provider):
        _, headers = _bootstrap(client)
        for slug, expected, output_type in cases:
            task = _create_assigned_task(
                client,
                headers,
                api_engine,
                "content_marketing",
                input_data={"request": slug},
            )
            response = client.post(
                f"{API}/specialists/tasks/{task['id']}/run",
                headers=headers,
                json={"specialist_slug": slug},
            )
            assert response.status_code == 200, (slug, response.text)
            body = response.json()
            assert body["specialist"]["slug"] == slug
            assert body["output"]["output_type"] == output_type
            assert body["result"] == expected
            assert body["task"]["status"] == "completed"
        assert len(provider.requests) == 3
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 3


def test_technology_specialists_validate_plans_and_automation_design(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    cases = [
        ("specialist-technology-planning", TECH_PLAN_RESULT, "technical_plan"),
        (
            "specialist-automation-engineering",
            AUTOMATION_RESULT,
            "automation_design",
        ),
    ]
    with _client([_result(payload) for _, payload, _ in cases]) as (client, provider):
        _, headers = _bootstrap(client)
        for slug, expected, output_type in cases:
            task = _create_assigned_task(
                client,
                headers,
                api_engine,
                "technology_automation",
                input_data={"request": slug},
            )
            response = client.post(
                f"{API}/specialists/tasks/{task['id']}/run",
                headers=headers,
                json={"specialist_slug": slug},
            )
            assert response.status_code == 200, (slug, response.text)
            body = response.json()
            assert body["specialist"]["slug"] == slug
            assert body["output"]["output_type"] == output_type
            assert body["result"] == expected
            assert body["task"]["status"] == "completed"
        assert len(provider.requests) == 2


def test_specialist_invalid_output_fails_and_retry_succeeds(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([_result({"summary": "不完整"}), _result(MARKET_RESULT)]) as (
        client,
        provider,
    ):
        _, headers = _bootstrap(client)
        task = _create_assigned_task(client, headers, api_engine, "market_research")
        first = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert first.status_code == 502
        assert first.json()["detail"]["code"] == "specialist_output_invalid"
        failed = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert failed["status"] == "failed"
        assert failed["model_call_count"] == 1
        assert Decimal(str(failed["cost_spent_usd"])) > 0
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 0
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 1 and usage[0].success is False
            assert session.scalar(select(func.count()).select_from(ErrorRecord)) == 1
            failed_row = session.get(Task, UUID(task["id"]))
            assert failed_row is not None and failed_row.last_error
            assert "research_scope" in failed_row.last_error

        second = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert second.status_code == 200, second.text
        assert second.json()["model_call"]["call_number"] == 2
        assert second.json()["task"]["status"] == "completed"
        assert len(provider.requests) == 2
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 1
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 2


def test_specialist_department_and_owner_guards(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([]) as (client, provider):
        _, headers = _bootstrap(client)
        member_headers = _create_member(client, headers)
        content_task = _create_assigned_task(client, headers, api_engine, "content_marketing")
        mismatch = client.post(
            f"{API}/specialists/tasks/{content_task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert mismatch.status_code == 409
        assert mismatch.json()["detail"]["code"] == "specialist_department_mismatch"

        member_denied = client.post(
            f"{API}/specialists/tasks/{content_task['id']}/run",
            headers=member_headers,
            json={"specialist_slug": "specialist-content-planning"},
        )
        assert member_denied.status_code == 403
        assert member_denied.json()["detail"]["code"] == "professional_permission_denied"
        assert provider.requests == []


def test_specialist_requires_live_calls_and_budget(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client(
        [],
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
        deepseek_api_key=None,
    ) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_assigned_task(client, headers, api_engine, "market_research")
        blocked = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert blocked.status_code == 409
        assert blocked.json()["detail"]["code"] == "model_calls_disabled"
        assert provider.requests == []

    with _client([], model_task_budget_usd=Decimal("0")) as (client, provider):
        headers = _login_founder(client)
        task = _create_assigned_task(client, headers, api_engine, "market_research")
        blocked = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert blocked.status_code == 409
        assert blocked.json()["detail"]["code"] == "model_budget_exceeded"
        assert provider.requests == []


def test_oversized_specialist_input_and_unknown_slug_are_rejected(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client([]) as (client, provider):
        _, headers = _bootstrap(client)
        task = _create_assigned_task(
            client,
            headers,
            api_engine,
            "market_research",
            input_data={"text": "x" * 22_000},
        )
        too_big = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert too_big.status_code == 422
        assert too_big.json()["detail"]["code"] == "specialist_input_too_large"
        assert provider.requests == []

        unknown = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-does-not-exist"},
        )
        assert unknown.status_code == 404
        assert unknown.json()["detail"]["code"] == "specialist_not_found"


def test_full_specialist_summary_quality_flow_awaits_human_approval(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    results = [
        _result(PLAN_PAYLOAD),
        _result(MARKET_RESULT),
        _result(CONTENT_RESULT),
        _result(SUMMARY_PAYLOAD),
        _result(QUALITY_PASS),
    ]
    with _client(results) as (client, provider):
        _, headers = _bootstrap(client)
        root = client.post(
            f"{API}/tasks",
            headers=headers,
            json={
                "title": "为中小企业 AI 办公助手准备市场与内容方案",
                "description": "只做规划与草稿，不对外发布。",
                "input_data": {"region": "中国大陆", "audience": "中小企业"},
            },
        ).json()
        plan = client.post(
            f"{API}/manager/tasks/{root['id']}/plan",
            headers=headers,
        )
        assert plan.status_code == 200, plan.text
        children = plan.json()["subtasks"]
        assert len(children) == 2

        for child, slug in (
            (children[0], "specialist-market-research"),
            (children[1], "specialist-content-planning"),
        ):
            budget = client.patch(
                f"{API}/tasks/{child['id']}",
                headers=headers,
                json={"cost_limit_usd": "0.10"},
            )
            assert budget.status_code == 200, budget.text
            run = client.post(
                f"{API}/specialists/tasks/{child['id']}/run",
                headers=headers,
                json={"specialist_slug": slug},
            )
            assert run.status_code == 200, run.text
            assert run.json()["task"]["status"] == "completed"

        # The later specialist sees the completed sibling's result summary/hypothesis.
        assert "聚焦中小企业办公场景" in provider.requests[2].messages[1].content
        early_quality = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert early_quality.status_code == 409
        assert len(provider.requests) == 3

        summary = client.post(f"{API}/manager/tasks/{root['id']}/summarize", headers=headers)
        assert summary.status_code == 200, summary.text
        assert summary.json()["task"]["status"] == "reviewing"
        assert len(provider.requests) == 4

        quality = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert quality.status_code == 200, quality.text
        quality_body = quality.json()
        assert quality_body["review"] == QUALITY_PASS
        assert quality_body["task"]["status"] == "awaiting_approval"
        assert quality_body["task"]["model_call_count"] == 3
        assert quality_body["task"]["output_data"]["quality_review"] == QUALITY_PASS
        assert quality_body["task"]["extra_data"]["quality_review"]["verdict"] == "pass"
        assert quality_body["task"]["extra_data"]["quality_review"]["status"] == "completed"
        assert "市场调研" in provider.requests[-1].messages[1].content
        assert "子任务均已完成" in provider.requests[-1].messages[1].content
        assert len(provider.requests) == 5

        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 2
            usage = list(session.scalars(select(ModelUsage)).all())
            assert len(usage) == 5
            assert sum(1 for row in usage if row.success) == 5
            reservations = list(session.scalars(select(ModelBudgetReservation)).all())
            assert len(reservations) == 5
            assert sorted(row.call_site for row in reservations) == [
                "manager_plan",
                "manager_summary",
                "quality_review",
                "specialist_run",
                "specialist_run",
            ]
            assert {row.state for row in reservations} == {"settled"}
            assert all(row.model_usage_id is not None for row in reservations)
            assert sum(row.actual_usd for row in reservations) == sum(
                row.total_cost_usd for row in usage
            )
            stored = session.get(Task, UUID(root["id"]))
            assert stored is not None and stored.status.value == "awaiting_approval"
            assert session.scalar(select(func.count()).select_from(ErrorRecord)) == 0

        logs = client.get(f"{API}/tasks/{root['id']}/logs", headers=headers).json()
        events = [item["event_type"] for item in logs["items"]]
        assert "quality.review_started" in events
        assert "quality.review_completed" in events
        repeat = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert repeat.status_code == 409
        assert len(provider.requests) == 5


def test_quality_review_can_fail_without_auto_approval(api_engine: Engine) -> None:
    _seed(api_engine)
    with _client([_result(QUALITY_FAIL)]) as (client, provider):
        _, headers = _bootstrap(client)
        root = client.post(
            f"{API}/tasks",
            headers=headers,
            json={"title": "待质量审核任务", "description": "已经有汇总的任务。"},
        )
        assert root.status_code == 201
        root = root.json()
        summarized = client.patch(
            f"{API}/tasks/{root['id']}",
            headers=headers,
            json={
                "status": "reviewing",
                "output_data": {"manager_summary": SUMMARY_PAYLOAD},
            },
        )
        assert summarized.status_code == 200, summarized.text
        child = client.post(
            f"{API}/tasks",
            headers=headers,
            json={
                "title": "已完成的子任务",
                "parent_task_id": root["id"],
                "input_data": {"expected_output": "摘要"},
            },
        )
        assert child.status_code == 201, child.text
        done = client.patch(
            f"{API}/tasks/{child.json()['id']}",
            headers=headers,
            json={"status": "completed", "result_summary": "已完成"},
        )
        assert done.status_code == 200, done.text

        review = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert review.status_code == 200, review.text
        body = review.json()
        assert body["review"]["verdict"] == "needs_revision"
        assert body["task"]["status"] == "failed"
        assert len(provider.requests) == 1
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(Output)) == 0
            error_record = session.scalar(select(ErrorRecord))
            assert (
                error_record is not None and error_record.error_type == "quality_review_not_passed"
            )
            stored = session.get(Task, UUID(root["id"]))
            assert stored is not None and stored.last_error
        repeated = client.post(f"{API}/quality/tasks/{root['id']}/review", headers=headers)
        assert repeated.status_code == 409
        assert len(provider.requests) == 1


def test_daily_budget_denial_returns_429_without_specialist_provider_call(
    api_engine: Engine,
) -> None:
    _seed(api_engine)
    with _client([_result(MARKET_RESULT)], model_daily_budget_cny=Decimal("0.001")) as (
        client,
        provider,
    ):
        _, headers = _bootstrap(client)
        task = _create_assigned_task(client, headers, api_engine, "market_research")
        response = client.post(
            f"{API}/specialists/tasks/{task['id']}/run",
            headers=headers,
            json={"specialist_slug": "specialist-market-research"},
        )
        assert response.status_code == 429, response.text
        assert response.json()["detail"]["code"] == "daily_model_budget_exceeded"
        assert provider.requests == []
        current = client.get(f"{API}/tasks/{task['id']}", headers=headers).json()
        assert current["status"] == "assigned"
        with Session(api_engine) as session:
            assert session.scalar(select(func.count()).select_from(ModelUsage)) == 0
            assert session.scalar(select(func.count()).select_from(ModelBudgetReservation)) == 0
