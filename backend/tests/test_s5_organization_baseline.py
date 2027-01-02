from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ai_company.db.models import Agent, Department
from ai_company.services.organization import (
    DEFAULT_DEPARTMENTS,
    GENERAL_MANAGER_SLUG,
    MVP_DEPARTMENT_HEADS,
    OrganizationSeedSummary,
    seed_default_organization,
)
from ai_company.services.specialist_catalog import SPECIALIST_DEFINITIONS

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

BUSINESS_DEPARTMENTS = {
    "strategy": "战略与管理部",
    "market_research": "市场研究部",
    "content_marketing": "内容营销部",
    "sales_customer_service": "销售与客服部",
    "product_rd": "产品研发部",
    "operations": "运营管理部",
    "finance": "财务分析部",
    "hr_admin": "行政人事部",
}
SUPPORT_CENTERS = {
    "technology_automation": "技术与自动化中心",
    "data_knowledge": "数据与知识中心",
    "security_quality": "安全与质量管理中心",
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


def _seed(engine: Engine) -> OrganizationSeedSummary:
    with Session(engine) as session:
        summary = seed_default_organization(session, model_name="deepseek-flash")
        session.commit()
    return summary


def test_eight_business_departments_exist_and_are_enumerable(api_engine: Engine) -> None:
    _seed(api_engine)
    with Session(api_engine) as session:
        departments = {
            department.code: department for department in session.scalars(select(Department)).all()
        }

    assert len(BUSINESS_DEPARTMENTS) == 8
    assert set(BUSINESS_DEPARTMENTS).issubset(departments)
    for code, expected_name in BUSINESS_DEPARTMENTS.items():
        department = departments[code]
        assert department.name == expected_name
        assert department.description
        assert department.is_active is True

    assert set(SUPPORT_CENTERS).issubset(departments)
    for code, expected_name in SUPPORT_CENTERS.items():
        assert departments[code].name == expected_name

    assert len(departments) == 11
    assert len([code for code in departments if code in BUSINESS_DEPARTMENTS]) == 8
    assert set(departments) == set(BUSINESS_DEPARTMENTS) | set(SUPPORT_CENTERS)
    assert {code for code, _ in DEFAULT_DEPARTMENTS} == set(departments)


def test_default_seed_roster_is_complete_and_idempotent(api_engine: Engine) -> None:
    first = _seed(api_engine)
    with Session(api_engine) as session:
        first_agents = {agent.slug: agent for agent in session.scalars(select(Agent)).all()}
        first_departments = {
            department.code: str(department.id)
            for department in session.scalars(select(Department)).all()
        }

    expected_heads = {slug for _, _, slug in MVP_DEPARTMENT_HEADS}
    expected_specialists = {definition.slug for definition in SPECIALIST_DEFINITIONS}
    assert first.created_departments == 11
    assert first.created_agents == 13
    assert len(first_agents) == 13
    assert set(first_agents) == {GENERAL_MANAGER_SLUG} | expected_heads | expected_specialists
    assert len(expected_heads) == 3
    assert len(expected_specialists) == 9
    expected_execution_specialists = {
        definition.slug
        for definition in SPECIALIST_DEFINITIONS
        if definition.agent_type == "specialist"
    }
    expected_reviewers = {
        definition.slug
        for definition in SPECIALIST_DEFINITIONS
        if definition.agent_type == "reviewer"
    }
    assert len(expected_execution_specialists) == 8
    assert len(expected_reviewers) == 1
    assert {
        slug for slug, agent in first_agents.items() if agent.agent_type == "department_head"
    } == expected_heads
    assert {
        slug for slug, agent in first_agents.items() if agent.agent_type == "specialist"
    } == expected_execution_specialists
    assert {
        slug for slug, agent in first_agents.items() if agent.agent_type == "reviewer"
    } == expected_reviewers
    assert {slug for slug, agent in first_agents.items() if agent.agent_type == "executive"} == {
        GENERAL_MANAGER_SLUG
    }
    assert len(first_departments) == 11

    second = _seed(api_engine)
    with Session(api_engine) as session:
        second_agents = {agent.slug: agent for agent in session.scalars(select(Agent)).all()}
        second_departments = {
            department.code: str(department.id)
            for department in session.scalars(select(Department)).all()
        }

    assert second.created_departments == 0
    assert second.created_agents == 0
    assert second_departments == first_departments
    assert set(second_agents) == set(first_agents)
