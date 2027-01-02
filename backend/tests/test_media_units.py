from __future__ import annotations

import hashlib
import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from ai_company.schemas.media import (
    MediaProjectCreate,
    MediaWorkflowRunCreate,
    WorkflowRunCompleteRequest,
)
from ai_company.services.media import canonical_json_bytes, manifest_sha256


def test_manifest_hash_is_canonical_and_order_independent() -> None:
    first = {"z": 1, "a": {"y": 2, "x": 3}, "text": "中文"}
    second = {"a": {"x": 3, "y": 2}, "text": "中文", "z": 1}
    expected = hashlib.sha256(
        json.dumps(first, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert manifest_sha256(first) == manifest_sha256(second) == expected
    assert (
        canonical_json_bytes(first)
        == json.dumps(first, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    )


def test_manifest_validation_rejects_nan_and_oversize() -> None:
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate(
            {"title": "t", "brief": "b", "manifest": {"value": float("nan")}}
        )
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate(
            {"title": "t", "brief": "b", "manifest": {"blob": "x" * 1_100_000}}
        )


def test_project_schema_boundaries() -> None:
    payload = {"title": "t", "brief": "b"}
    assert MediaProjectCreate.model_validate(payload).manifest == {"schema_version": 1}
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate({**payload, "deadline_at": "2026-12-31T10:00:00"})
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate(
            {**payload, "target_platforms": [f"p{i}" for i in range(21)]}
        )
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate({**payload, "target_platforms": [""]})
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate({**payload, "target_platforms": ["x" * 81]})
    assert MediaProjectCreate.model_validate(
        {**payload, "target_platforms": ["douyin", "douyin"]}
    ).target_platforms == ["douyin"]
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate({**payload, "unexpected": True})
    with pytest.raises(ValidationError):
        MediaProjectCreate.model_validate({"brief": "b"})


def test_workflow_schema_boundaries() -> None:
    base = {
        "workflow_code": "WF-MEDIA-05",
        "project_id": "00000000-0000-0000-0000-000000000001",
        "idempotency_key": "unit-boundary",
    }
    with pytest.raises(ValidationError):
        MediaWorkflowRunCreate.model_validate({**base, "max_retries": 11})
    with pytest.raises(ValidationError):
        MediaWorkflowRunCreate.model_validate({**base, "workflow_code": "WF-MEDIA-15"})
    with pytest.raises(ValidationError):
        MediaWorkflowRunCreate.model_validate(
            {k: v for k, v in base.items() if k != "idempotency_key"}
        )
    with pytest.raises(ValidationError):
        WorkflowRunCompleteRequest(cost_usd=Decimal("-0.01"))
    with pytest.raises(ValidationError):
        WorkflowRunCompleteRequest(cost_usd=Decimal("100000000"))
    with pytest.raises(ValidationError):
        WorkflowRunCompleteRequest(cost_usd=Decimal("1.1234567"))
    with pytest.raises(ValidationError):
        WorkflowRunCompleteRequest(output_summary={"x": float("inf")})
    with pytest.raises(ValidationError):
        WorkflowRunCompleteRequest(output_summary={"x": float("nan")})
    valid = WorkflowRunCompleteRequest(
        cost_usd=Decimal("99999999.999999"),
        output_summary={"x": "ok"},
    )
    assert valid.cost_usd == Decimal("99999999.999999")
