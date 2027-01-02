from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ApprovalStatusValue = Literal["pending", "approved", "rejected", "cancelled", "expired"]


class ApprovalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    task_id: UUID
    operation_type: str = Field(min_length=1, max_length=80)
    summary: str = Field(min_length=1, max_length=2000)
    payload: dict[str, Any] = Field(default_factory=dict)
    expires_at: datetime


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=2000)


class ApprovalWithdrawRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    note: str | None = Field(default=None, max_length=2000)


class ApprovalRead(BaseModel):
    id: UUID
    task_id: UUID
    operation_type: str
    summary: str
    operation_payload: dict[str, Any]
    operation_payload_sha256: str
    status: ApprovalStatusValue
    requested_by_id: UUID | None
    approver_id: UUID | None
    decision_note: str | None
    requested_at: datetime
    decided_at: datetime | None
    expires_at: datetime | None
    consumption: dict[str, Any] | None
    task_status: str


class ApprovalListResponse(BaseModel):
    items: list[ApprovalRead]
    total: int
    limit: int
    offset: int
