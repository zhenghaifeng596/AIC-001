from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ai_company.db.enums import MediaVersionStatus

WorkflowRunStatus = Literal[
    "queued",
    "running",
    "succeeded",
    "failed",
    "timed_out",
    "cancelled",
]
WorkflowCode = Literal[
    "WF-MEDIA-01",
    "WF-MEDIA-02",
    "WF-MEDIA-03",
    "WF-MEDIA-04",
    "WF-MEDIA-05",
    "WF-MEDIA-06",
    "WF-MEDIA-07",
    "WF-MEDIA-08",
    "WF-MEDIA-09",
    "WF-MEDIA-10",
    "WF-MEDIA-11",
    "WF-MEDIA-12",
    "WF-MEDIA-13",
    "WF-MEDIA-14",
]


def _require_timezone(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        raise ValueError("datetime must include a timezone offset")
    return value


def _require_finite_json_object(value: dict[str, Any], *, field_name: str) -> dict[str, Any]:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} 必须是可规范化 JSON 对象且不能包含 NaN/Infinity") from exc
    if len(encoded) > 1_000_000:
        raise ValueError(f"{field_name} 不能超过 1,000,000 字节")
    return value


class MediaProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=240)
    brief: str = Field(min_length=1, max_length=20_000)
    target_platforms: list[str] = Field(default_factory=list, max_length=20)
    deadline_at: datetime | None = None
    source_task_id: UUID | None = None
    manifest: dict[str, Any] = Field(default_factory=lambda: {"schema_version": 1})

    @field_validator("deadline_at")
    @classmethod
    def deadline_must_include_timezone(cls, value: datetime | None) -> datetime | None:
        return _require_timezone(value)

    @field_validator("target_platforms")
    @classmethod
    def target_platforms_must_be_bounded(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            if not item or len(item) > 80 or any(ord(char) < 32 for char in item):
                raise ValueError("target platform entries must be 1-80 printable characters")
            cleaned.append(item)
        return list(dict.fromkeys(cleaned))

    @field_validator("manifest")
    @classmethod
    def manifest_must_be_canonicalizable(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _require_finite_json_object(value, field_name="manifest")


class MediaVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    manifest: dict[str, Any]

    @field_validator("manifest")
    @classmethod
    def manifest_must_be_canonicalizable(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _require_finite_json_object(value, field_name="manifest")


class MediaVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    version_no: int
    parent_version_id: UUID | None
    status: MediaVersionStatus
    manifest: dict[str, Any]
    manifest_sha256: str
    is_current: bool
    created_by_id: UUID | None
    created_at: datetime
    updated_at: datetime


class MediaProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_number: str
    title: str
    brief: str
    source_task_id: UUID | None
    owner_id: UUID | None
    created_by_id: UUID | None
    target_platforms: list[str]
    deadline_at: datetime | None
    extra_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class MediaProjectDetail(MediaProjectRead):
    current_version: MediaVersionRead | None = None


class MediaProjectListResponse(BaseModel):
    items: list[MediaProjectRead]
    total: int
    limit: int
    offset: int


class MediaVersionListResponse(BaseModel):
    items: list[MediaVersionRead]
    total: int
    limit: int
    offset: int


class MediaWorkflowRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    workflow_code: WorkflowCode
    project_id: UUID
    version_id: UUID | None = None
    idempotency_key: str = Field(min_length=1, max_length=255)
    max_retries: int = Field(default=1, ge=0, le=10)
    timeout_at: datetime | None = None

    @field_validator("timeout_at")
    @classmethod
    def timeout_must_include_timezone(cls, value: datetime | None) -> datetime | None:
        return _require_timezone(value)


class MediaWorkflowRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workflow_code: str
    workflow_version: int
    project_id: UUID
    version_id: UUID | None
    task_id: UUID | None
    status: WorkflowRunStatus
    current_step: str | None
    idempotency_key: str
    input_sha256: str | None
    attempt_count: int
    max_retries: int
    timeout_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
    cost_usd: Decimal
    error_code: str | None
    error_message: str | None
    output_summary: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class MediaWorkflowRunListResponse(BaseModel):
    items: list[MediaWorkflowRunRead]
    total: int
    limit: int
    offset: int


class WorkflowRunCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    output_summary: dict[str, Any] = Field(default_factory=dict)
    cost_usd: Decimal = Field(
        default=Decimal("0"),
        ge=Decimal("0"),
        le=Decimal("99999999.999999"),
        max_digits=14,
        decimal_places=6,
    )

    @field_validator("output_summary")
    @classmethod
    def output_summary_must_be_finite_json(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _require_finite_json_object(value, field_name="output_summary")


class WorkflowRunFailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    error_code: str = Field(min_length=1, max_length=100)
    error_message: str = Field(min_length=1, max_length=4_000)
