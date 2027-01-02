from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ai_company.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from ai_company.db.enums import MediaVersionStatus, TaskStatus

TASK_STATUS_ENUM = SAEnum(
    TaskStatus,
    name="task_status",
    values_callable=lambda enum: [member.value for member in enum],
    validate_strings=True,
)

MEDIA_VERSION_STATUS_ENUM = SAEnum(
    MediaVersionStatus,
    name="media_version_status",
    values_callable=lambda enum: [member.value for member in enum],
    validate_strings=True,
)


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "departments"
    __table_args__ = (Index("ix_departments_parent_id", "parent_id"),)

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('founder', 'admin', 'manager', 'reviewer', 'member')",
            name="role_valid",
        ),
        Index("ix_users_department_id", "department_id"),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, server_default=text("'member'"))
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class Agent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agents"
    __table_args__ = (
        CheckConstraint(
            "agent_type IN ('executive', 'department_head', 'specialist', 'reviewer', 'support')",
            name="agent_type_valid",
        ),
        CheckConstraint("max_calls_per_task BETWEEN 1 AND 100", name="max_calls_per_task_range"),
        Index("ix_agents_department_id", "department_id"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    agent_type: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'specialist'")
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    model_provider: Mapped[str | None] = mapped_column(String(50))
    model_name: Mapped[str | None] = mapped_column(String(100))
    system_prompt: Mapped[str | None] = mapped_column(Text)
    settings: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    max_calls_per_task: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("10")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class AgentTool(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_tools"
    __table_args__ = (
        UniqueConstraint("agent_id", "tool_name", name="uq_agent_tools_agent_tool"),
        Index("ix_agent_tools_tool_name", "tool_name"),
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False
    )
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    permissions: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="status_valid"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        Index("ix_projects_owner_id", "owner_id"),
    )

    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class KnowledgeDoc(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_docs"
    __table_args__ = (
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("checksum_sha256 ~ '^[0-9a-f]{64}$'", name="checksum_sha256_format"),
        CheckConstraint("jsonb_typeof(tags) = 'array'", name="tags_array"),
        Index("ix_knowledge_docs_project_id", "project_id"),
        Index("ix_knowledge_docs_checksum_sha256", "checksum_sha256"),
    )

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text)
    source_uri: Mapped[str | None] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(
        String(120), nullable=False, server_default=text("'text/plain'")
    )
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class Workflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "workflows"
    __table_args__ = (
        CheckConstraint("code ~ '^WF[0-9]{2}$'", name="code_format"),
        CheckConstraint("jsonb_typeof(definition) = 'object'", name="definition_object"),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("timeout_seconds > 0", name="timeout_positive"),
        CheckConstraint("max_retries BETWEEN 0 AND 10", name="max_retries_range"),
        CheckConstraint("max_calls > 0", name="max_calls_positive"),
        CheckConstraint("duplicate_window_seconds >= 0", name="duplicate_window_nonnegative"),
    )

    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    definition: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    timeout_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("300")
    )
    max_retries: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("2"))
    max_calls: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    duplicate_window_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("60")
    )


class Task(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("task_number ~ '^TASK-[0-9]{8}-[0-9]{4}$'", name="task_number_format"),
        CheckConstraint("priority BETWEEN 1 AND 5", name="priority_range"),
        CheckConstraint("retry_count >= 0", name="retry_count_nonnegative"),
        CheckConstraint("max_retries BETWEEN 0 AND 20", name="max_retries_range"),
        CheckConstraint("model_call_count >= 0", name="model_call_count_nonnegative"),
        CheckConstraint("max_model_calls > 0", name="max_model_calls_positive"),
        CheckConstraint("cost_limit_usd >= 0", name="cost_limit_nonnegative"),
        CheckConstraint("cost_spent_usd >= 0", name="cost_spent_nonnegative"),
        CheckConstraint("jsonb_typeof(input_data) = 'object'", name="input_data_object"),
        CheckConstraint("jsonb_typeof(output_data) = 'object'", name="output_data_object"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        Index("ix_tasks_status", "status"),
        Index("ix_tasks_status_created_at", "status", "created_at"),
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_parent_task_id", "parent_task_id"),
        Index("ix_tasks_created_by_id", "created_by_id"),
        Index("ix_tasks_department_id", "department_id"),
        Index("ix_tasks_assigned_agent_id", "assigned_agent_id"),
        Index("ix_tasks_workflow_id", "workflow_id"),
    )

    task_number: Mapped[str] = mapped_column(String(24), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    status: Mapped[TaskStatus] = mapped_column(
        TASK_STATUS_ENUM,
        nullable=False,
        server_default=text("'pending'::task_status"),
    )
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("3"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL")
    )
    parent_task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    assigned_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="SET NULL")
    )
    input_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    output_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    result_summary: Mapped[str | None] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("2"))
    model_call_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    max_model_calls: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    cost_limit_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    cost_spent_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class TaskLog(TimestampMixin, Base):
    __tablename__ = "task_logs"
    __table_args__ = (
        CheckConstraint(
            "level IN ('debug', 'info', 'warning', 'error', 'critical')",
            name="level_valid",
        ),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_nonnegative"),
        CheckConstraint("jsonb_typeof(details) = 'object'", name="details_object"),
        Index("ix_task_logs_task_created_at", "task_id", "created_at"),
        Index("ix_task_logs_agent_id", "agent_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    level: Mapped[str] = mapped_column(String(16), nullable=False, server_default=text("'info'"))
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    from_status: Mapped[TaskStatus | None] = mapped_column(
        SAEnum(
            TaskStatus,
            name="task_status",
            values_callable=lambda enum: [member.value for member in enum],
            create_type=False,
        )
    )
    to_status: Mapped[TaskStatus | None] = mapped_column(
        SAEnum(
            TaskStatus,
            name="task_status",
            values_callable=lambda enum: [member.value for member in enum],
            create_type=False,
        )
    )
    details: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer)


class Approval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled', 'expired')",
            name="status_valid",
        ),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="payload_object"),
        Index("ix_approvals_task_status", "task_id", "status"),
        Index("ix_approvals_approver_id", "approver_id"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    operation_type: Mapped[str] = mapped_column(String(80), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'pending'")
    )
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    approver_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    decision_note: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Output(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "outputs"
    __table_args__ = (
        CheckConstraint(
            "content IS NOT NULL OR file_uri IS NOT NULL", name="content_or_file_required"
        ),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("size_bytes IS NULL OR size_bytes >= 0", name="size_nonnegative"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        UniqueConstraint("task_id", "title", "version", name="uq_outputs_task_title_version"),
        Index("ix_outputs_task_id", "task_id"),
        Index("ix_outputs_agent_id", "agent_id"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("approvals.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    output_type: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default=text("'text'")
    )
    content: Mapped[str | None] = mapped_column(Text)
    file_uri: Mapped[str | None] = mapped_column(Text)
    mime_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class Performance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "performance"
    __table_args__ = (
        Index("ix_performance_agent_metric", "agent_id", "metric_name"),
        Index("ix_performance_task_id", "task_id"),
    )

    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False)
    metric_value: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(30))
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    notes: Mapped[str | None] = mapped_column(Text)


class ErrorRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "errors"
    __table_args__ = (
        CheckConstraint("retry_count >= 0", name="retry_count_nonnegative"),
        Index("ix_errors_task_id", "task_id"),
        Index("ix_errors_agent_id", "agent_id"),
        Index("ix_errors_resolved", "is_resolved"),
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="SET NULL")
    )
    error_type: Mapped[str] = mapped_column(String(100), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    resolution: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelUsage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "model_usage"
    __table_args__ = (
        CheckConstraint("prompt_tokens >= 0", name="prompt_tokens_nonnegative"),
        CheckConstraint("completion_tokens >= 0", name="completion_tokens_nonnegative"),
        CheckConstraint("total_tokens >= 0", name="total_tokens_nonnegative"),
        CheckConstraint("input_cost_usd >= 0", name="input_cost_nonnegative"),
        CheckConstraint("output_cost_usd >= 0", name="output_cost_nonnegative"),
        CheckConstraint("total_cost_usd >= 0", name="total_cost_nonnegative"),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="latency_nonnegative"),
        Index("ix_model_usage_task_id", "task_id"),
        Index("ix_model_usage_agent_id", "agent_id"),
        Index("ix_model_usage_provider_model", "provider", "model_name"),
        Index("ix_model_usage_called_at", "called_at"),
    )

    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(128))
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    completion_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    input_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    output_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    total_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'USD'"))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    error_message: Mapped[str | None] = mapped_column(Text)
    called_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SystemSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "system_settings"
    __table_args__ = (
        Index("ix_system_settings_category", "category"),
        Index("ix_system_settings_updated_by_id", "updated_by_id"),
    )

    key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    value: Mapped[object] = mapped_column(JSONB, nullable=False)
    category: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default=text("'general'")
    )
    description: Mapped[str | None] = mapped_column(Text)
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


# ---------------------------------------------------------------------------
# V3 media center (new tables; existing stage 0-5 tables are unchanged)
# ---------------------------------------------------------------------------


class MediaProject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_projects"
    __table_args__ = (
        CheckConstraint(
            "project_number ~ '^MEDIA-[0-9]{8}-[0-9]{4}$'", name="project_number_format"
        ),
        CheckConstraint("jsonb_typeof(target_platforms) = 'array'", name="target_platforms_array"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        Index("ix_media_projects_owner_id", "owner_id"),
        Index("ix_media_projects_source_task_id", "source_task_id"),
    )

    project_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    brief: Mapped[str] = mapped_column(Text, nullable=False)
    source_task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    target_platforms: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_versions"
    __table_args__ = (
        CheckConstraint("version_no > 0", name="version_no_positive"),
        CheckConstraint("manifest_sha256 ~ '^[0-9a-f]{64}$'", name="manifest_sha256_format"),
        CheckConstraint("jsonb_typeof(manifest) = 'object'", name="manifest_object"),
        UniqueConstraint("project_id", "version_no", name="uq_media_versions_project_version"),
        Index(
            "uq_media_versions_project_current",
            "project_id",
            unique=True,
            postgresql_where=text("is_current"),
        ),
        Index("ix_media_versions_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="SET NULL")
    )
    status: Mapped[MediaVersionStatus] = mapped_column(
        MEDIA_VERSION_STATUS_ENUM,
        nullable=False,
        server_default=text("'draft'::media_version_status"),
    )
    manifest: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )


class MediaAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_assets"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('image', 'video', 'audio', 'subtitle', 'cover', 'reference_image', 'other')",
            name="kind_valid",
        ),
        CheckConstraint("size_bytes >= 0", name="size_bytes_nonnegative"),
        CheckConstraint("width IS NULL OR width > 0", name="width_positive"),
        CheckConstraint("height IS NULL OR height > 0", name="height_positive"),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_nonnegative"),
        CheckConstraint("fps IS NULL OR fps > 0", name="fps_positive"),
        CheckConstraint("checksum_sha256 ~ '^[0-9a-f]{64}$'", name="checksum_sha256_format"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        UniqueConstraint("object_bucket", "object_key", name="uq_media_assets_object_location"),
        Index("ix_media_assets_project_id", "project_id"),
        Index("ix_media_assets_source_job_id", "source_job_id"),
        Index("ix_media_assets_checksum_sha256", "checksum_sha256"),
        Index("ix_media_assets_created_at", "created_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    source_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_generation_jobs.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    object_bucket: Mapped[str] = mapped_column(String(128), nullable=False)
    object_key: Mapped[str] = mapped_column(Text, nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger)
    fps: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    provider: Mapped[str | None] = mapped_column(String(80))
    provider_asset_id: Mapped[str | None] = mapped_column(String(255))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaGenerationJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('image_generate', 'image_reference', 'image_edit', "
            "'video_text_to_video', 'video_image_to_video', 'tts', 'asr', "
            "'render', 'transcode', 'subtitle', 'audio_mix', 'cover')",
            name="kind_valid",
        ),
        CheckConstraint(
            "status IN ('queued', 'submitted', 'running', 'succeeded', 'failed', "
            "'timed_out', 'cancelled', 'needs_reconciliation')",
            name="status_valid",
        ),
        CheckConstraint(
            "cost_category IS NULL OR cost_category IN ('image_generation', "
            "'video_generation', 'voice_generation', 'speech_recognition', "
            "'video_processing', 'storage', 'publishing_api')",
            name="cost_category_valid",
        ),
        CheckConstraint("attempt_no > 0", name="attempt_no_positive"),
        CheckConstraint("max_attempts BETWEEN 1 AND 20", name="max_attempts_range"),
        CheckConstraint(
            "estimated_cost_usd IS NULL OR estimated_cost_usd >= 0",
            name="estimated_cost_nonnegative",
        ),
        CheckConstraint(
            "actual_cost_usd IS NULL OR actual_cost_usd >= 0",
            name="actual_cost_nonnegative",
        ),
        CheckConstraint("jsonb_typeof(request) = 'object'", name="request_object"),
        CheckConstraint("jsonb_typeof(usage) = 'object'", name="usage_object"),
        CheckConstraint("jsonb_typeof(output_asset_ids) = 'array'", name="output_asset_ids_array"),
        UniqueConstraint("idempotency_key", name="uq_media_generation_jobs_idempotency_key"),
        Index("ix_media_generation_jobs_status_poll", "status", "next_poll_at"),
        Index("ix_media_generation_jobs_project_id", "project_id"),
        Index("ix_media_generation_jobs_version_id", "version_id"),
        Index("ix_media_generation_jobs_task_id", "task_id"),
        Index(
            "ix_media_generation_jobs_provider_job",
            "provider",
            "provider_job_id",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(160))
    provider_job_id: Mapped[str | None] = mapped_column(String(255))
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    retry_of_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_generation_jobs.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'queued'"))
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("2"))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    request: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    usage: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    output_asset_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    cost_category: Mapped[str | None] = mapped_column(String(30))
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    actual_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'USD'"))
    price_version: Mapped[str | None] = mapped_column(String(80))
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class MediaTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_templates"
    __table_args__ = (
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("width IS NULL OR width > 0", name="width_positive"),
        CheckConstraint("height IS NULL OR height > 0", name="height_positive"),
        CheckConstraint("fps IS NULL OR fps > 0", name="fps_positive"),
        CheckConstraint(
            "duration_min_seconds IS NULL OR duration_min_seconds >= 0",
            name="duration_min_nonnegative",
        ),
        CheckConstraint(
            "duration_max_seconds IS NULL OR duration_max_seconds >= 0",
            name="duration_max_nonnegative",
        ),
        CheckConstraint(
            "duration_min_seconds IS NULL OR duration_max_seconds IS NULL "
            "OR duration_max_seconds >= duration_min_seconds",
            name="duration_range_valid",
        ),
        CheckConstraint(
            "max_bitrate_kbps IS NULL OR max_bitrate_kbps > 0",
            name="max_bitrate_positive",
        ),
        CheckConstraint("jsonb_typeof(spec) = 'object'", name="spec_object"),
        Index("ix_media_templates_kind_is_active", "kind", "is_active"),
    )

    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    aspect_ratio: Mapped[str | None] = mapped_column(String(20))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    fps: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    duration_min_seconds: Mapped[int | None] = mapped_column(Integer)
    duration_max_seconds: Mapped[int | None] = mapped_column(Integer)
    codec: Mapped[str | None] = mapped_column(String(40))
    max_bitrate_kbps: Mapped[int | None] = mapped_column(Integer)
    subtitle_style: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    platform_rules: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    spec: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class MediaBrandProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_brand_profiles"
    __table_args__ = (
        CheckConstraint("version > 0", name="version_positive"),
        Index("ix_media_brand_profiles_is_active", "is_active"),
    )

    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    tone_of_voice: Mapped[str | None] = mapped_column(Text)
    colors: Mapped[list[str] | dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    fonts: Mapped[list[str] | dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    logo_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    banned_claims: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    required_disclaimers: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    approved_messaging: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    compliance_notes: Mapped[str | None] = mapped_column(Text)
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaRight(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_rights"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'cleared', 'restricted', 'expired', 'revoked')",
            name="status_valid",
        ),
        CheckConstraint("jsonb_typeof(allowed_uses) = 'object'", name="allowed_uses_object"),
        CheckConstraint(
            "jsonb_typeof(allowed_platforms) = 'array'", name="allowed_platforms_array"
        ),
        CheckConstraint("jsonb_typeof(territory) = 'array'", name="territory_array"),
        CheckConstraint("jsonb_typeof(restrictions) = 'object'", name="restrictions_object"),
        CheckConstraint(
            "valid_from IS NULL OR valid_until IS NULL OR valid_until >= valid_from",
            name="validity_range",
        ),
        Index("ix_media_rights_asset_status", "asset_id", "status"),
        Index("ix_media_rights_valid_until", "valid_until"),
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False
    )
    rights_type: Mapped[str] = mapped_column(String(80), nullable=False)
    license_name: Mapped[str | None] = mapped_column(String(160))
    license_uri: Mapped[str | None] = mapped_column(Text)
    license_evidence: Mapped[str | None] = mapped_column(Text)
    proof_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    allowed_uses: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    allowed_platforms: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    territory: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attribution_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    attribution_text: Mapped[str | None] = mapped_column(Text)
    restrictions: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'pending'")
    )
    checked_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class MediaReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_reviews"
    __table_args__ = (
        CheckConstraint("review_no > 0", name="review_no_positive"),
        CheckConstraint(
            "verdict IN ('pass', 'revision_required', 'rejected')",
            name="verdict_valid",
        ),
        CheckConstraint(
            "overall_score IS NULL OR overall_score BETWEEN 0 AND 100",
            name="overall_score_range",
        ),
        CheckConstraint(
            "reviewed_manifest_sha256 ~ '^[0-9a-f]{64}$'",
            name="reviewed_manifest_sha256_format",
        ),
        CheckConstraint("jsonb_typeof(checks) = 'object'", name="checks_object"),
        CheckConstraint("jsonb_typeof(dimensions) = 'object'", name="dimensions_object"),
        CheckConstraint("jsonb_typeof(blocking_issues) = 'array'", name="blocking_issues_array"),
        CheckConstraint("jsonb_typeof(report) = 'object'", name="report_object"),
        CheckConstraint("jsonb_typeof(model_usage_ids) = 'array'", name="model_usage_ids_array"),
        CheckConstraint("cost_usd >= 0", name="cost_nonnegative"),
        UniqueConstraint("version_id", "review_no", name="uq_media_reviews_version_review_no"),
        Index("ix_media_reviews_version_verdict", "version_id", "verdict"),
        Index("ix_media_reviews_project_id", "project_id"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="CASCADE"), nullable=False
    )
    review_no: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewer_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    review_type: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default=text("'automated_quality'")
    )
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    overall_score: Mapped[int | None] = mapped_column(Integer)
    checks: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    dimensions: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    blocking_issues: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    report: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    reviewed_manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    model_usage_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )


class MediaApproval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_approvals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'revision_required', 'rejected', "
            "'revoked', 'expired')",
            name="status_valid",
        ),
        CheckConstraint("manifest_sha256 ~ '^[0-9a-f]{64}$'", name="manifest_sha256_format"),
        CheckConstraint(
            "status NOT IN ('approved', 'revision_required', 'rejected') "
            "OR (approver_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="decision_fields_required",
        ),
        CheckConstraint(
            "status <> 'revoked' OR revoked_at IS NOT NULL",
            name="revoked_at_required",
        ),
        Index("ix_media_approvals_version_status", "version_id", "status"),
        Index("ix_media_approvals_expires_at", "expires_at"),
        Index(
            "uq_media_approvals_version_pending",
            "version_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "uq_media_approvals_version_approved",
            "version_id",
            unique=True,
            postgresql_where=text("status = 'approved'"),
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="CASCADE"), nullable=False
    )
    review_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_reviews.id", ondelete="SET NULL")
    )
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'pending'")
    )
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    approver_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_reason: Mapped[str | None] = mapped_column(Text)


class MediaPublication(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_publications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'publishing', 'published', 'failed', "
            "'cancelled', 'needs_reconciliation')",
            name="status_valid",
        ),
        CheckConstraint(
            "content_manifest_sha256 ~ '^[0-9a-f]{64}$'",
            name="content_manifest_sha256_format",
        ),
        CheckConstraint("attempt_no > 0", name="attempt_no_positive"),
        CheckConstraint("max_attempts BETWEEN 1 AND 20", name="max_attempts_range"),
        CheckConstraint("cost_usd >= 0", name="cost_nonnegative"),
        CheckConstraint(
            "jsonb_typeof(response_summary) = 'object'", name="response_summary_object"
        ),
        UniqueConstraint("idempotency_key", name="uq_media_publications_idempotency_key"),
        Index("ix_media_publications_version_target", "version_id", "target_id"),
        Index("ix_media_publications_status", "status"),
        Index(
            "uq_media_publications_active_target",
            "version_id",
            "target_id",
            unique=True,
            postgresql_where=text("status IN ('publishing', 'published', 'needs_reconciliation')"),
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="CASCADE"), nullable=False
    )
    approval_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_approvals.id"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_publish_targets.id"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    content_manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'queued'"))
    external_publication_id: Mapped[str | None] = mapped_column(String(255))
    external_url: Mapped[str | None] = mapped_column(Text)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("2"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    response_summary: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


# ---------------------------------------------------------------------------
# V3 support tables (budget, workflow, cost, publish targets and tool audit)
# ---------------------------------------------------------------------------


class MediaVersionAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_version_assets"
    __table_args__ = (
        CheckConstraint(
            "role IN ('image', 'video', 'audio', 'subtitle', 'cover', 'reference_image', 'other')",
            name="role_valid",
        ),
        CheckConstraint("sort_order >= 0", name="sort_order_nonnegative"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        UniqueConstraint(
            "version_id", "asset_id", "role", name="uq_media_version_assets_version_asset_role"
        ),
        Index("ix_media_version_assets_version_id", "version_id"),
        Index("ix_media_version_assets_asset_id", "asset_id"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="CASCADE"), nullable=False
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaCostEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_cost_entries"
    __table_args__ = (
        CheckConstraint(
            "category IN ('image_generation', 'video_generation', 'voice_generation', "
            "'speech_recognition', 'video_processing', 'storage', 'publishing_api')",
            name="category_valid",
        ),
        CheckConstraint("amount >= 0", name="amount_nonnegative"),
        CheckConstraint("amount_usd >= 0", name="amount_usd_nonnegative"),
        CheckConstraint("fx_rate IS NULL OR fx_rate > 0", name="fx_rate_positive"),
        CheckConstraint("quantity IS NULL OR quantity >= 0", name="quantity_nonnegative"),
        CheckConstraint("jsonb_typeof(usage) = 'object'", name="usage_object"),
        Index("ix_media_cost_entries_category_occurred", "category", "occurred_at"),
        Index("ix_media_cost_entries_project_id", "project_id"),
        Index("ix_media_cost_entries_task_id", "task_id"),
        Index("ix_media_cost_entries_job_id", "job_id"),
        Index("ix_media_cost_entries_publication_id", "publication_id"),
    )

    category: Mapped[str] = mapped_column(String(30), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(80))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="SET NULL")
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_generation_jobs.id", ondelete="SET NULL")
    )
    publication_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_publications.id", ondelete="SET NULL")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'USD'"))
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    fx_rate: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    unit: Mapped[str | None] = mapped_column(String(50))
    price_version: Mapped[str | None] = mapped_column(String(80))
    usage: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MediaBudgetPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_budget_policies"
    __table_args__ = (
        CheckConstraint("scope IN ('task', 'project', 'day', 'month')", name="scope_valid"),
        CheckConstraint("limit_usd >= 0", name="limit_nonnegative"),
        CheckConstraint(
            "generation_count_limit IS NULL OR generation_count_limit > 0",
            name="generation_count_limit_positive",
        ),
        UniqueConstraint("scope", "scope_ref", name="uq_media_budget_policies_scope_ref"),
        Index("ix_media_budget_policies_is_active", "is_active"),
    )

    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    scope_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    limit_usd: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default=text("'USD'"))
    hard_stop: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pause_reason: Mapped[str | None] = mapped_column(Text)
    generation_count_limit: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)


class MediaBudgetReservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_budget_reservations"
    __table_args__ = (
        CheckConstraint("state IN ('held', 'settled', 'released')", name="state_valid"),
        CheckConstraint(
            "(job_id IS NOT NULL) <> (publication_id IS NOT NULL)",
            name="exactly_one_payment_ref",
        ),
        CheckConstraint("reserved_usd >= 0", name="reserved_nonnegative"),
        CheckConstraint("actual_usd IS NULL OR actual_usd >= 0", name="actual_nonnegative"),
        CheckConstraint(
            "state <> 'settled' OR (actual_usd IS NOT NULL AND settled_at IS NOT NULL)",
            name="settled_fields_required",
        ),
        CheckConstraint(
            "state <> 'released' OR released_at IS NOT NULL",
            name="released_at_required",
        ),
        CheckConstraint(
            "actual_usd IS NULL OR actual_usd <= reserved_usd",
            name="actual_within_reserved",
        ),
        UniqueConstraint("policy_id", "job_id", name="uq_media_budget_reservations_policy_job"),
        UniqueConstraint(
            "policy_id", "publication_id", name="uq_media_budget_reservations_policy_publication"
        ),
        Index("ix_media_budget_reservations_job_id", "job_id"),
        Index("ix_media_budget_reservations_publication_id", "publication_id"),
        Index("ix_media_budget_reservations_expires_at", "expires_at"),
    )

    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_budget_policies.id"), nullable=False
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_generation_jobs.id", ondelete="SET NULL")
    )
    publication_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_publications.id", ondelete="SET NULL")
    )
    reserved_usd: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    actual_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    state: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'held'"))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MediaPublishTarget(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_publish_targets"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(scopes) = 'array'", name="scopes_array"),
        CheckConstraint("jsonb_typeof(extra_data) = 'object'", name="extra_data_object"),
        UniqueConstraint("platform", "account_label", name="uq_media_publish_targets_account"),
        Index("ix_media_publish_targets_platform_is_active", "platform", "is_active"),
    )

    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    account_label: Mapped[str] = mapped_column(String(160), nullable=False)
    credential_ref: Mapped[str | None] = mapped_column(String(255))
    scopes: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authorization_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extra_data: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaWorkflowRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_workflow_runs"
    __table_args__ = (
        CheckConstraint(
            "workflow_code ~ '^WF-MEDIA-(0[1-9]|1[0-4])$'",
            name="workflow_code_format",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'timed_out', 'cancelled')",
            name="status_valid",
        ),
        CheckConstraint("workflow_version > 0", name="workflow_version_positive"),
        CheckConstraint("attempt_count >= 0", name="attempt_count_nonnegative"),
        CheckConstraint("max_retries BETWEEN 0 AND 10", name="max_retries_range"),
        CheckConstraint("cost_usd >= 0", name="cost_nonnegative"),
        CheckConstraint(
            "input_sha256 IS NULL OR input_sha256 ~ '^[0-9a-f]{64}$'",
            name="input_sha256_format",
        ),
        CheckConstraint("jsonb_typeof(output_summary) = 'object'", name="output_summary_object"),
        UniqueConstraint("idempotency_key", name="uq_media_workflow_runs_idempotency_key"),
        Index("ix_media_workflow_runs_workflow_status", "workflow_code", "status"),
        Index("ix_media_workflow_runs_project_id", "project_id"),
        Index("ix_media_workflow_runs_timeout_at", "timeout_at"),
    )

    workflow_code: Mapped[str] = mapped_column(String(20), nullable=False)
    workflow_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_projects.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_versions.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'queued'"))
    current_step: Mapped[str | None] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    input_sha256: Mapped[str | None] = mapped_column(String(64))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    max_retries: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("1"))
    timeout_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    output_summary: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class MediaPublicationMetric(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "media_publication_metrics"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(metrics) = 'object'", name="metrics_object"),
        CheckConstraint("jsonb_typeof(raw_payload) = 'object'", name="raw_payload_object"),
        Index(
            "ix_media_publication_metrics_publication_observed",
            "publication_id",
            "observed_at",
        ),
    )

    publication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_publications.id", ondelete="CASCADE"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    source: Mapped[str] = mapped_column(
        String(80), nullable=False, server_default=text("'platform_api'")
    )
    metrics: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    raw_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class ToolExecution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tool_executions"
    __table_args__ = (
        CheckConstraint(
            "permission_decision IN ('allowed', 'denied')",
            name="permission_decision_valid",
        ),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_nonnegative"),
        CheckConstraint("cost_usd >= 0", name="cost_nonnegative"),
        CheckConstraint(
            "jsonb_typeof(arguments_summary) = 'object'", name="arguments_summary_object"
        ),
        CheckConstraint("jsonb_typeof(result_summary) = 'object'", name="result_summary_object"),
        Index("ix_tool_executions_agent_id", "agent_id"),
        Index("ix_tool_executions_task_id", "task_id"),
        Index("ix_tool_executions_tool_started", "tool_name", "started_at"),
    )

    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agents.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    approval_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("approvals.id", ondelete="SET NULL")
    )
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str | None] = mapped_column(String(80))
    permission_decision: Mapped[str] = mapped_column(String(20), nullable=False)
    workspace_path: Mapped[str | None] = mapped_column(Text)
    arguments_summary: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    result_summary: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    success: Mapped[bool | None] = mapped_column(Boolean)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), nullable=False, server_default=text("0.000000")
    )


# ---------------------------------------------------------------------------
# A4: application-level daily model budget and authentication throttling
# ---------------------------------------------------------------------------


class AuthLoginThrottle(TimestampMixin, Base):
    """Per-email login throttle state, keyed by a hash (no user enumeration)."""

    __tablename__ = "auth_login_throttles"
    __table_args__ = (CheckConstraint("failed_attempts >= 0", name="failed_attempts_nonnegative"),)

    email_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    first_failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ModelBudgetDay(TimestampMixin, Base):
    """One row per Asia/Shanghai budget day; locked for budget decisions."""

    __tablename__ = "model_budget_days"
    __table_args__ = (
        CheckConstraint("limit_cny > 0 AND limit_cny <= 100", name="limit_cny_valid"),
    )

    budget_day: Mapped[date] = mapped_column(Date, primary_key=True)
    limit_cny: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)


class ModelBudgetReservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-call pre-authorization and settlement ledger entry."""

    __tablename__ = "model_budget_reservations"
    __table_args__ = (
        CheckConstraint(
            "call_site IN ('manager_plan', 'manager_summary', 'specialist_run', 'quality_review')",
            name="call_site_valid",
        ),
        CheckConstraint(
            "state IN ('held', 'settled', 'released', 'unreconciled')",
            name="state_valid",
        ),
        CheckConstraint("reserved_usd > 0", name="reserved_usd_positive"),
        CheckConstraint("reserved_cny > 0", name="reserved_cny_positive"),
        CheckConstraint("fx_rate_cny_per_usd > 0", name="fx_rate_positive"),
        CheckConstraint("actual_usd IS NULL OR actual_usd >= 0", name="actual_usd_nonnegative"),
        CheckConstraint("actual_cny IS NULL OR actual_cny >= 0", name="actual_cny_nonnegative"),
        CheckConstraint(
            "state <> 'settled' OR (actual_usd IS NOT NULL AND actual_cny IS NOT NULL "
            "AND settled_at IS NOT NULL)",
            name="settled_fields_required",
        ),
        CheckConstraint(
            "state <> 'released' OR (released_at IS NOT NULL AND actual_usd IS NULL "
            "AND actual_cny IS NULL)",
            name="released_fields_required",
        ),
        CheckConstraint(
            "state <> 'held' OR (actual_usd IS NULL AND actual_cny IS NULL "
            "AND settled_at IS NULL AND released_at IS NULL AND unreconciled_at IS NULL)",
            name="held_fields_required",
        ),
        CheckConstraint(
            "state <> 'unreconciled' OR unreconciled_at IS NOT NULL",
            name="unreconciled_fields_required",
        ),
        Index("ix_model_budget_reservations_day_state", "budget_day", "state"),
        Index("ix_model_budget_reservations_task_id", "task_id"),
    )

    budget_day: Mapped[date] = mapped_column(
        Date, ForeignKey("model_budget_days.budget_day"), nullable=False
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    call_site: Mapped[str] = mapped_column(String(40), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    request_fingerprint_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reserved_usd: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    reserved_cny: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    fx_rate_cny_per_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'held'"))
    actual_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    actual_cny: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    model_usage_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_usage.id", ondelete="SET NULL"),
        unique=True,
    )
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unreconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    resolution_note: Mapped[str | None] = mapped_column(Text)
    evidence_ref: Mapped[str | None] = mapped_column(String(500))


class ModelBudgetAdjustment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only founder-entered positive bill adjustment (e.g. invoice extra)."""

    __tablename__ = "model_budget_adjustments"
    __table_args__ = (
        CheckConstraint("amount_usd > 0", name="amount_usd_positive"),
        CheckConstraint("amount_cny > 0", name="amount_cny_positive"),
        CheckConstraint("fx_rate_cny_per_usd > 0", name="fx_rate_positive"),
    )

    budget_day: Mapped[date] = mapped_column(
        Date, ForeignKey("model_budget_days.budget_day"), nullable=False
    )
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_budget_reservations.id", ondelete="SET NULL"),
    )
    kind: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default=text("'invoice_extra'")
    )
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    amount_cny: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    fx_rate_cny_per_usd: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
