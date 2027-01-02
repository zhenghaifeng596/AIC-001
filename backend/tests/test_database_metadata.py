from __future__ import annotations

from sqlalchemy import Enum as SAEnum
from sqlalchemy import UniqueConstraint

from ai_company.db.base import Base
from ai_company.db.enums import MediaVersionStatus, TaskStatus
from ai_company.db.models import MediaApproval, MediaVersion, Task

EXPECTED_BASE_TABLES = {
    "users",
    "departments",
    "agents",
    "agent_tools",
    "tasks",
    "task_logs",
    "workflows",
    "knowledge_docs",
    "projects",
    "approvals",
    "outputs",
    "performance",
    "errors",
    "model_usage",
    "system_settings",
}

EXPECTED_V3_TABLES = {
    "media_projects",
    "media_versions",
    "media_assets",
    "media_generation_jobs",
    "media_templates",
    "media_brand_profiles",
    "media_rights",
    "media_reviews",
    "media_approvals",
    "media_publications",
    "media_version_assets",
    "media_cost_entries",
    "media_budget_policies",
    "media_budget_reservations",
    "media_publish_targets",
    "media_workflow_runs",
    "media_publication_metrics",
    "tool_executions",
}

EXPECTED_A4_TABLES = {
    "auth_login_throttles",
    "model_budget_days",
    "model_budget_reservations",
    "model_budget_adjustments",
}
A4_NATURAL_KEY_TABLES = {
    "auth_login_throttles": ["email_key"],
    "model_budget_days": ["budget_day"],
}

EXPECTED_TABLES = EXPECTED_BASE_TABLES | EXPECTED_V3_TABLES | EXPECTED_A4_TABLES


def test_metadata_contains_all_planned_tables() -> None:
    assert set(Base.metadata.tables) == EXPECTED_TABLES
    assert len(EXPECTED_BASE_TABLES) == 15
    assert len(EXPECTED_V3_TABLES) == 18
    assert len(EXPECTED_A4_TABLES) == 4
    assert len(Base.metadata.tables) == 37


def test_every_table_has_id_created_at_and_updated_at() -> None:
    for name, table in Base.metadata.tables.items():
        with_subtest = table.columns
        assert "created_at" in with_subtest, name
        assert "updated_at" in with_subtest, name
        if name in A4_NATURAL_KEY_TABLES:
            assert table.primary_key.columns.keys() == A4_NATURAL_KEY_TABLES[name], name
            continue
        assert "id" in with_subtest, name
        assert table.primary_key.columns.keys() == ["id"], name


def test_task_status_uses_the_nine_required_database_values() -> None:
    status_type = Task.__table__.c.status.type
    assert isinstance(status_type, SAEnum)
    assert status_type.name == "task_status"
    assert tuple(status_type.enums) == tuple(status.value for status in TaskStatus)
    assert tuple(status_type.enums) == (
        "pending",
        "analyzing",
        "assigned",
        "running",
        "reviewing",
        "awaiting_approval",
        "completed",
        "failed",
        "cancelled",
    )


def test_task_number_and_input_data_have_database_constraints() -> None:
    constraint_names = {constraint.name for constraint in Task.__table__.constraints}
    assert "ck_tasks_task_number_format" in constraint_names
    assert "ck_tasks_input_data_object" in constraint_names
    assert "ck_tasks_output_data_object" in constraint_names
    assert any(
        isinstance(constraint, UniqueConstraint) and constraint.columns.keys() == ["task_number"]
        for constraint in Task.__table__.constraints
    )


def test_task_foreign_keys_cover_workflow_agent_and_department() -> None:
    referenced_tables = {
        foreign_key.column.table.name for foreign_key in Task.__table__.foreign_keys
    }
    assert {"agents", "departments", "tasks", "users", "workflows"}.issubset(referenced_tables)


def test_media_version_status_uses_the_nine_required_database_values() -> None:
    status_type = MediaVersion.__table__.c.status.type
    assert isinstance(status_type, SAEnum)
    assert status_type.name == "media_version_status"
    assert tuple(status_type.enums) == tuple(status.value for status in MediaVersionStatus)
    assert tuple(status_type.enums) == (
        "draft",
        "quality_check",
        "awaiting_approval",
        "revision_required",
        "approved",
        "publishing",
        "published",
        "rejected",
        "publish_failed",
    )


def test_v3_version_and_approval_index_names_exist() -> None:
    version_indexes = {index.name for index in MediaVersion.__table__.indexes}
    approval_indexes = {index.name for index in MediaApproval.__table__.indexes}
    assert "uq_media_versions_project_current" in version_indexes
    assert "uq_media_approvals_version_pending" in approval_indexes
    assert "uq_media_approvals_version_approved" in approval_indexes


def test_v3_approval_decision_fields_are_guarded_by_a_check_constraint() -> None:
    checks = {constraint.name for constraint in MediaApproval.__table__.constraints}
    assert "ck_media_approvals_decision_fields_required" in checks
    assert "ck_media_approvals_revoked_at_required" in checks
