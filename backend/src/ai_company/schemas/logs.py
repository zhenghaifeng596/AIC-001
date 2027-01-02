from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ai_company.db.enums import TaskStatus

LogLevel = Literal["debug", "info", "warning", "error", "critical"]


class TaskLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: UUID
    agent_id: UUID | None
    level: str
    event_type: str
    message: str
    from_status: TaskStatus | None
    to_status: TaskStatus | None
    details: dict[str, Any]
    duration_ms: int | None
    created_at: datetime
    updated_at: datetime


class TaskLogListResponse(BaseModel):
    items: list[TaskLogRead]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: str


HealthDatabaseReason = Literal["database_unavailable", "database_timeout"]
HealthWorkerState = Literal[
    "healthy",
    "missing",
    "corrupt",
    "stale",
    "stopped",
    "identity_mismatch",
    "not_required",
    "unknown",
]
HealthWorkerReason = Literal[
    "worker_not_required",
    "worker_missing",
    "worker_corrupt",
    "worker_stale",
    "worker_stopped",
    "worker_identity_mismatch",
    "worker_unconfigured",
    "worker_path_unsafe",
    "worker_permissions_invalid",
    "worker_owner_mismatch",
    "worker_time_invalid",
    "worker_too_large",
    "database_unavailable",
    "database_timeout",
]


class HealthLiveResponse(BaseModel):
    status: Literal["alive"]
    service: str
    version: str
    environment: str


class HealthDatabaseCheck(BaseModel):
    ok: bool
    reason: HealthDatabaseReason | None = None


class HealthWorkerCheck(BaseModel):
    required: bool
    evaluated: bool
    ok: bool | None
    state: HealthWorkerState
    last_seen_at: datetime | None = None
    age_seconds: float | None = None
    reason: HealthWorkerReason | None = None


class HealthReadyChecks(BaseModel):
    database: HealthDatabaseCheck
    worker: HealthWorkerCheck


class HealthReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    worker_required: bool
    checks: HealthReadyChecks
    checked_at: datetime
