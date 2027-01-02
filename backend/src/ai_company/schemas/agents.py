from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AgentType = Literal["executive", "department_head", "specialist", "reviewer", "support"]


class AgentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,79}$")
    description: str | None = Field(default=None, max_length=5000)
    agent_type: AgentType = "specialist"
    department_id: UUID | None = None
    model_provider: str | None = Field(default=None, max_length=50)
    model_name: str | None = Field(default=None, max_length=100)
    system_prompt: str | None = Field(default=None, max_length=20_000)
    settings: dict[str, Any] = Field(default_factory=dict)
    max_calls_per_task: int = Field(default=10, ge=1, le=100)
    is_active: bool = True


class AgentRead(AgentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class AgentListResponse(BaseModel):
    items: list[AgentRead]
    total: int
    limit: int
    offset: int
