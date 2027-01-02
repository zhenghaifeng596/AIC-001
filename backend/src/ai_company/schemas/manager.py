from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_company.schemas.knowledge_citations import ModelKnowledgeCitation
from ai_company.schemas.tasks import TaskRead


def _clean_nonempty_items(items: list[str], field_name: str) -> list[str]:
    cleaned = [item.strip() for item in items]
    if any(not item for item in cleaned):
        raise ValueError(f"{field_name} cannot contain blank items")
    return cleaned


class ManagerSubtask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    title: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=1, max_length=1200)
    department_code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    priority: int = Field(ge=1, le=5)
    expected_output: str = Field(min_length=1, max_length=1000)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=8)
    # T1: design-only technical-center subtasks must bind to an explicitly
    # available service from the technology-center catalogue.  Other
    # departments must leave this unset.
    technology_service_id: str | None = Field(
        default=None,
        pattern=r"^TC-SVC-[A-Z0-9][A-Z0-9-]{1,31}$",
    )

    @field_validator("acceptance_criteria")
    @classmethod
    def criteria_must_be_nonempty(cls, value: list[str]) -> list[str]:
        return _clean_nonempty_items(value, "acceptance_criteria")


class ManagerPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    task_summary: str = Field(min_length=1, max_length=2500)
    goal: str = Field(min_length=1, max_length=1000)
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    deliverables: list[str] = Field(min_length=1, max_length=20)
    subtasks: list[ManagerSubtask] = Field(min_length=1, max_length=10)
    knowledge_citations: list[ModelKnowledgeCitation] = Field(
        default_factory=list,
        exclude=True,
        max_length=4,
    )

    @field_validator("assumptions", "constraints", "deliverables")
    @classmethod
    def text_lists_must_be_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _clean_nonempty_items(value, str(info.field_name))

    @model_validator(mode="after")
    def subtask_keys_must_be_unique(self) -> ManagerPlan:
        keys = [subtask.key for subtask in self.subtasks]
        if len(keys) != len(set(keys)):
            raise ValueError("subtask keys must be unique")
        return self


class ManagerSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    executive_summary: str = Field(min_length=1, max_length=10_000)
    key_findings: list[str] = Field(min_length=1, max_length=20)
    deliverables: list[str] = Field(default_factory=list, max_length=20)
    risks: list[str] = Field(default_factory=list, max_length=20)
    next_actions: list[str] = Field(default_factory=list, max_length=20)
    requires_human_approval: bool = True
    knowledge_citations: list[ModelKnowledgeCitation] = Field(
        default_factory=list,
        exclude=True,
        max_length=4,
    )

    @field_validator("key_findings", "deliverables", "risks", "next_actions")
    @classmethod
    def text_lists_must_be_nonempty(cls, value: list[str], info: Any) -> list[str]:
        return _clean_nonempty_items(value, str(info.field_name))


class ModelCallRead(BaseModel):
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cache_hit_tokens: int
    cost_usd: Decimal
    currency: str = "USD"
    call_number: int
    latency_ms: int


class ManagerPlanResponse(BaseModel):
    task: TaskRead
    subtasks: list[TaskRead]
    plan: ManagerPlan
    model_call: ModelCallRead


class ManagerSummaryResponse(BaseModel):
    task: TaskRead
    summary: ManagerSummary
    model_call: ModelCallRead
