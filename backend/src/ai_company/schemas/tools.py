from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ToolName = Literal[
    "repo.read",
    "repo.write",
    "tests.run",
    "git.status",
    "git.diff",
    "git.current_branch",
    "git.create_branch",
    "git.stage",
    "git.commit",
]
Decision = Literal["allowed", "denied"]

TOOL_NAMES: tuple[str, ...] = (
    "repo.read",
    "repo.write",
    "tests.run",
    "git.status",
    "git.diff",
    "git.current_branch",
    "git.create_branch",
    "git.stage",
    "git.commit",
)
PATH_TOOLS = frozenset({"repo.read", "repo.write", "tests.run", "git.stage"})
BRANCH_MUTATION_TOOLS = frozenset({"repo.write", "git.create_branch", "git.stage", "git.commit"})
BRANCH_PREFIX_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,69}$")


def _validate_relative_path(value: str) -> str:
    if not value or "\x00" in value or "\n" in value or "\r" in value:
        raise ValueError("allowed path must be a non-empty single-line relative path")
    if value.startswith("/") or ".." in value.split("/"):
        raise ValueError("allowed path must not be absolute or contain '..'")
    if any(ord(character) < 32 for character in value):
        raise ValueError("allowed path contains control characters")
    return value


class ToolGrantPermissions(BaseModel):
    """Stored in AgentTool.permissions; default deny if absent or malformed."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    allowed_paths: list[str] = Field(default_factory=list, max_length=50)
    allowed_branch_prefixes: list[str] = Field(default_factory=list, max_length=20)
    max_timeout_seconds: float = Field(default=30.0, ge=0.1, le=60)
    max_calls_per_task: int = Field(default=20, ge=1, le=100)
    max_read_bytes: int = Field(default=20_000, ge=1, le=1_000_000)
    # This first gateway iteration exposes no network or environment reader tool.
    allow_network: Literal[False] = False
    allow_env_read: Literal[False] = False

    @field_validator("allowed_paths")
    @classmethod
    def validate_allowed_paths(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(_validate_relative_path(item) for item in value))

    @field_validator("allowed_branch_prefixes")
    @classmethod
    def validate_branch_prefixes(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            if ".." in item or not BRANCH_PREFIX_PATTERN.fullmatch(item):
                raise ValueError("invalid allowed branch prefix")
            cleaned.append(item)
        return list(dict.fromkeys(cleaned))


class ToolGrantUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    description: str | None = Field(default=None, max_length=1000)
    permissions: ToolGrantPermissions
    is_enabled: bool = True


class ToolGrantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_id: UUID
    tool_name: str
    description: str | None
    permissions: ToolGrantPermissions
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class ToolGrantListResponse(BaseModel):
    items: list[ToolGrantRead]
    total: int
    limit: int
    offset: int


class ToolCatalogItem(BaseModel):
    name: ToolName
    description: str
    mutation: bool
    branch_guarded: bool


class ToolCatalogResponse(BaseModel):
    tools: list[ToolCatalogItem]


class ToolExecutionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    agent_id: UUID
    tool_name: ToolName
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID | None
    agent_id: UUID | None
    requested_by_user_id: UUID | None
    approval_id: UUID | None
    tool_name: str
    action: str | None
    permission_decision: Decision
    workspace_path: str | None
    arguments_summary: dict[str, Any]
    result_summary: dict[str, Any]
    success: bool | None
    exit_code: int | None
    duration_ms: int | None
    started_at: datetime
    finished_at: datetime | None
    error_code: str | None
    error_message: str | None
    cost_usd: Decimal
    created_at: datetime
    updated_at: datetime


class ToolExecutionListResponse(BaseModel):
    items: list[ToolExecutionRead]
    total: int
    limit: int
    offset: int
