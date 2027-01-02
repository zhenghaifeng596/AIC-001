from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_company.db.models import Agent, Department
from ai_company.services.specialist_catalog import (
    SPECIALIST_DEFINITIONS,
    TASK_EXECUTOR_DEPARTMENT_CODES,
)

GENERAL_MANAGER_SLUG = "ai-general-manager"

# 八大业务部门与三个公共支撑中心。
DEFAULT_DEPARTMENTS: tuple[tuple[str, str], ...] = (
    ("strategy", "战略与管理部"),
    ("market_research", "市场研究部"),
    ("content_marketing", "内容营销部"),
    ("sales_customer_service", "销售与客服部"),
    ("product_rd", "产品研发部"),
    ("operations", "运营管理部"),
    ("finance", "财务分析部"),
    ("hr_admin", "行政人事部"),
    ("technology_automation", "技术与自动化中心"),
    ("data_knowledge", "数据与知识中心"),
    ("security_quality", "安全与质量管理中心"),
)

# 第一版 MVP 的三位部门主管。后续阶段再扩展其余角色。
MVP_DEPARTMENT_HEADS: tuple[tuple[str, str, str], ...] = (
    ("market_research", "市场研究部主管", "head-market-research"),
    ("content_marketing", "内容营销部主管", "head-content-marketing"),
    ("technology_automation", "技术部主管", "head-technology-automation"),
)


@dataclass(frozen=True)
class OrganizationSeedSummary:
    total_departments: int
    created_departments: int
    total_agents: int
    created_agents: int
    general_manager_id: str
    available_department_codes: tuple[str, ...]
    specialist_slugs: tuple[str, ...]


def seed_default_organization(
    db: Session, *, model_name: str = "deepseek-flash"
) -> OrganizationSeedSummary:
    """Idempotently seed departments and the minimal MVP management roster."""

    created_departments = 0
    departments = {
        department.code: department for department in db.scalars(select(Department)).all()
    }
    for code, name in DEFAULT_DEPARTMENTS:
        if code in departments:
            continue
        department = Department(name=name, code=code, description=f"AI-COMPANY {name}")
        db.add(department)
        departments[code] = department
        created_departments += 1
    db.flush()

    created_agents = 0
    agents_by_slug = {agent.slug: agent for agent in db.scalars(select(Agent)).all()}

    manager = agents_by_slug.get(GENERAL_MANAGER_SLUG)
    if manager is None:
        manager = Agent(
            name="AI总经理",
            slug=GENERAL_MANAGER_SLUG,
            description="负责任务接收、理解、拆解、分配与结果汇总。",
            agent_type="executive",
            department_id=departments["strategy"].id,
            model_provider="deepseek",
            model_name=model_name,
            max_calls_per_task=2,
        )
        db.add(manager)
        agents_by_slug[GENERAL_MANAGER_SLUG] = manager
        created_agents += 1

    for department_code, name, slug in MVP_DEPARTMENT_HEADS:
        if slug in agents_by_slug:
            continue
        agent = Agent(
            name=name,
            slug=slug,
            description=f"{departments[department_code].name}的部门主管。",
            agent_type="department_head",
            department_id=departments[department_code].id,
            model_provider="deepseek",
            model_name=model_name,
            max_calls_per_task=5,
        )
        db.add(agent)
        agents_by_slug[slug] = agent
        created_agents += 1

    for definition in SPECIALIST_DEFINITIONS:
        if definition.slug in agents_by_slug:
            continue
        if definition.kind == "quality_review":
            max_calls_per_task = 5
        elif definition.kind in {"technology_implementation", "technology_qa"}:
            max_calls_per_task = 10
        else:
            max_calls_per_task = 2
        agent = Agent(
            name=definition.name,
            slug=definition.slug,
            description=definition.description,
            agent_type=definition.agent_type,
            department_id=departments[definition.department_code].id,
            model_provider="deepseek",
            model_name=model_name,
            system_prompt=(
                f"你是 AI-COMPANY 的{definition.name}。{definition.description}\n"
                f"{definition.guidance}"
            ),
            settings={"specialist_kind": definition.kind, "schema_version": 1},
            max_calls_per_task=max_calls_per_task,
        )
        db.add(agent)
        agents_by_slug[definition.slug] = agent
        created_agents += 1
    db.flush()

    # Counts use a fresh query after flush and include any pre-existing rows.
    total_departments = int(db.scalar(select(func.count()).select_from(Department)) or 0)
    total_agent_count = int(db.scalar(select(func.count()).select_from(Agent)) or 0)
    return OrganizationSeedSummary(
        total_departments=total_departments,
        created_departments=created_departments,
        total_agents=total_agent_count,
        created_agents=created_agents,
        general_manager_id=str(manager.id),
        available_department_codes=tuple(
            code for code, _, _ in MVP_DEPARTMENT_HEADS if code in TASK_EXECUTOR_DEPARTMENT_CODES
        ),
        specialist_slugs=tuple(definition.slug for definition in SPECIALIST_DEFINITIONS),
    )
