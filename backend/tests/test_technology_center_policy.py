from __future__ import annotations

import pytest

from ai_company.services.organization import DEFAULT_DEPARTMENTS
from ai_company.services.specialist_catalog import SPECIALIST_DEFINITIONS
from ai_company.services.technology_center import (
    ACTIVE_TECHNOLOGY_SERVICE_IDS,
    AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
    BUSINESS_DEPARTMENT_CODES,
    BUSINESS_SERVICE_MATRIX,
    RACI_MATRIX,
    RACI_ROLE_IDS,
    T1_NOT_AUTHORIZED_ACTIONS,
    TECHNOLOGY_CENTER_DEPARTMENT_CODE,
    TECHNOLOGY_CENTER_HEAD_SLUG,
    TECHNOLOGY_CENTER_MEMBER_SLUGS,
    TECHNOLOGY_CENTER_POLICY_VERSION,
    TECHNOLOGY_CENTER_ROLE_COUNT,
    TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
    TECHNOLOGY_RESPONSIBILITIES,
    TECHNOLOGY_SERVICE_CATALOG,
    TECHNOLOGY_SERVICE_FLOW,
    manager_planning_context,
    validate_technology_center_policy,
    validate_technology_service_assignment,
)


def test_policy_uses_existing_three_roles_and_no_new_execution_roles() -> None:
    validate_technology_center_policy()
    assert TECHNOLOGY_CENTER_ROLE_COUNT == 3
    assert set(TECHNOLOGY_CENTER_MEMBER_SLUGS) == {
        "head-technology-automation",
        "specialist-technology-planning",
        "specialist-automation-engineering",
    }
    assert TECHNOLOGY_CENTER_HEAD_SLUG == "head-technology-automation"
    assert TECHNOLOGY_PLANNING_SPECIALIST_SLUG == "specialist-technology-planning"
    assert AUTOMATION_ENGINEERING_SPECIALIST_SLUG == "specialist-automation-engineering"
    tech_definitions = {
        item.slug: item
        for item in SPECIALIST_DEFINITIONS
        if item.department_code == TECHNOLOGY_CENTER_DEPARTMENT_CODE
    }
    assert set(tech_definitions) == {
        TECHNOLOGY_PLANNING_SPECIALIST_SLUG,
        AUTOMATION_ENGINEERING_SPECIALIST_SLUG,
    }
    assert tech_definitions[TECHNOLOGY_PLANNING_SPECIALIST_SLUG].output_type == "technical_plan"
    assert tech_definitions[AUTOMATION_ENGINEERING_SPECIALIST_SLUG].output_type == (
        "automation_design"
    )
    assert all(
        item.slug not in {"tech-software-engineer", "tech-qa-engineer"}
        for item in SPECIALIST_DEFINITIONS
    )


def test_six_responsibilities_cover_eight_business_departments_and_services() -> None:
    assert len(TECHNOLOGY_RESPONSIBILITIES) == 6
    assert BUSINESS_DEPARTMENT_CODES == tuple(
        code for code, _ in DEFAULT_DEPARTMENTS[:8] if code != TECHNOLOGY_CENTER_DEPARTMENT_CODE
    )
    assert len(BUSINESS_SERVICE_MATRIX) == 8
    assert {item["department_code"] for item in BUSINESS_SERVICE_MATRIX} == set(
        BUSINESS_DEPARTMENT_CODES
    )
    responsibility_ids = {item["id"] for item in TECHNOLOGY_RESPONSIBILITIES}
    assert len(responsibility_ids) == 6
    for department in BUSINESS_SERVICE_MATRIX:
        assert {cell["responsibility_id"] for cell in department["cells"]} == responsibility_ids
        assert len(department["cells"]) == 6
        assert all(cell["active_service_ids"] for cell in department["cells"])
    assert ACTIVE_TECHNOLOGY_SERVICE_IDS == ("TC-SVC-01", "TC-SVC-02")
    active_ids = set(ACTIVE_TECHNOLOGY_SERVICE_IDS)
    assert {item["service_id"] for item in TECHNOLOGY_SERVICE_CATALOG[:2]} == active_ids
    assert {
        item["service_id"]
        for item in TECHNOLOGY_SERVICE_CATALOG
        if item["status"] == "AVAILABLE_T1_DESIGN_ONLY"
    } == active_ids
    assert len(TECHNOLOGY_SERVICE_CATALOG) == 7
    for responsibility in TECHNOLOGY_RESPONSIBILITIES:
        assert set(responsibility["active_service_ids"]) <= active_ids
        assert responsibility["t1_status"] == "DESIGN_ONLY"
    assert len(T1_NOT_AUTHORIZED_ACTIONS) >= 8


def test_raci_has_single_accountability_and_complete_capability_coverage() -> None:
    assert len(RACI_MATRIX) == 18
    assert len(RACI_ROLE_IDS) == len(set(RACI_ROLE_IDS)) == 8
    responsibility_ids = {item["id"] for item in TECHNOLOGY_RESPONSIBILITIES}
    capability_rows = {row["activity_id"] for row in RACI_MATRIX}
    assert responsibility_ids <= capability_rows
    for row in RACI_MATRIX:
        assignments = row["assignments"]
        assert set(assignments) <= set(RACI_ROLE_IDS)
        assert sum(1 for value in assignments.values() if "A" in value) == 1
        assert any("R" in value for value in assignments.values())
    process_stages = [item["stage_code"] for item in TECHNOLOGY_SERVICE_FLOW]
    assert process_stages == [
        "RECEIVED",
        "ANALYZED",
        "TECHNICAL_SOLUTION",
        "AUTOMATION_DESIGN",
        "ASSIGNED",
        "QUALITY_REVIEW",
        "AWAITING_HUMAN_APPROVAL",
        "FEEDBACK",
    ]


def test_manager_planning_context_only_advertises_available_design_services() -> None:
    context = manager_planning_context()
    assert context["catalog_version"] == TECHNOLOGY_CENTER_POLICY_VERSION
    assert context["department_code"] == TECHNOLOGY_CENTER_DEPARTMENT_CODE
    assert [item["service_id"] for item in context["available_services"]] == [
        "TC-SVC-01",
        "TC-SVC-02",
    ]
    assert all(
        item["service_id"] not in {"TC-SVC-03", "TC-SVC-04", "TC-SVC-05", "TC-SVC-06", "TC-SVC-07"}
        for item in context["available_services"]
    )
    assert "technology_service_id" in context["routing_rules"]
    assert "代码实现" in context["routing_rules"]
    assert "不配置 n8n" in context["available_services"][1]["not_included"]


def test_service_assignment_requires_exactly_one_available_t1_service() -> None:
    assert (
        validate_technology_service_assignment("technology_automation", "TC-SVC-01")[
            "executor_specialist_slug"
        ]
        == TECHNOLOGY_PLANNING_SPECIALIST_SLUG
    )
    assert (
        validate_technology_service_assignment("technology_automation", "TC-SVC-02")[
            "executor_specialist_slug"
        ]
        == AUTOMATION_ENGINEERING_SPECIALIST_SLUG
    )
    assert validate_technology_service_assignment("finance", None) is None
    with pytest.raises(ValueError, match="必须填写"):
        validate_technology_service_assignment("technology_automation", None)
    with pytest.raises(ValueError, match="不可用"):
        validate_technology_service_assignment("technology_automation", "TC-SVC-03")
    with pytest.raises(ValueError, match="未知技术服务"):
        validate_technology_service_assignment("technology_automation", "TC-SVC-99")
    with pytest.raises(ValueError, match="仅 technology_automation"):
        validate_technology_service_assignment("finance", "TC-SVC-01")
