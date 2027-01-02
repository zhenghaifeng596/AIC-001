from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_company.db.enums import TaskStatus

TASK_NUMBER_PATTERN = re.compile(r"^TASK-[0-9]{8}-[0-9]{4}$")


class TaskBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=20_000)
    priority: int = Field(default=3, ge=1, le=5)
    project_id: UUID | None = None
    parent_task_id: UUID | None = None
    department_id: UUID | None = None
    deadline_at: datetime | None = None
    input_data: dict[str, Any] = Field(default_factory=dict)

    @field_validator("deadline_at")
    @classmethod
    def deadline_must_include_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("deadline_at must include a timezone offset")
        return value


class TaskCreate(TaskBase):
    pass


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_number: str = Field(pattern=r"^TASK-[0-9]{8}-[0-9]{4}$")
    status: TaskStatus
    created_by_id: UUID | None
    assigned_agent_id: UUID | None
    workflow_id: UUID | None
    output_data: dict[str, Any]
    result_summary: str | None
    retry_count: int
    max_retries: int
    model_call_count: int
    max_model_calls: int
    cost_limit_usd: Decimal
    cost_spent_usd: Decimal
    extra_data: dict[str, Any]
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=20_000)
    priority: int | None = Field(default=None, ge=1, le=5)
    status: TaskStatus | None = None
    project_id: UUID | None = None
    parent_task_id: UUID | None = None
    department_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    workflow_id: UUID | None = None
    deadline_at: datetime | None = None
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    result_summary: str | None = None
    max_retries: int | None = Field(default=None, ge=0, le=20)
    max_model_calls: int | None = Field(default=None, ge=1, le=1000)
    cost_limit_usd: Decimal | None = Field(default=None, ge=0)

    @field_validator("deadline_at")
    @classmethod
    def deadline_must_include_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("deadline_at must include a timezone offset")
        return value

    @model_validator(mode="after")
    def changes_must_not_be_empty_or_null_out_required_fields(self) -> TaskUpdate:
        if not self.model_fields_set:
            raise ValueError("至少需要提供一个要修改的字段")
        required_fields = {
            "title",
            "description",
            "priority",
            "status",
            "input_data",
            "output_data",
            "max_retries",
            "max_model_calls",
            "cost_limit_usd",
        }
        invalid = sorted(
            field
            for field in required_fields
            if field in self.model_fields_set and getattr(self, field) is None
        )
        if invalid:
            raise ValueError(f"这些字段不能为空: {', '.join(invalid)}")
        return self


class TaskListResponse(BaseModel):
    items: list[TaskRead]
    total: int
    limit: int
    offset: int
