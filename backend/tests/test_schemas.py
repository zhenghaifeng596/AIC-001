from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from ai_company.db.enums import TaskStatus
from ai_company.schemas.tasks import TaskCreate, TaskRead, TaskUpdate
from ai_company.task_numbers import format_task_number


def test_task_create_strips_title_and_applies_safe_defaults() -> None:
    task = TaskCreate(title="  市场调研：AI 办公市场  ")

    assert task.title == "市场调研：AI 办公市场"
    assert task.priority == 3
    assert task.input_data == {}
    assert task.deadline_at is None


def test_task_create_rejects_empty_title_and_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="   ")
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({"title": "合法标题", "unknown": "not-allowed"})


@pytest.mark.parametrize("priority", [0, 6])
def test_priority_must_be_between_one_and_five(priority: int) -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="合法标题", priority=priority)


def test_task_input_must_be_an_object() -> None:
    with pytest.raises(ValidationError):
        TaskCreate.model_validate({"title": "合法标题", "input_data": ["坏数据"]})


def test_deadline_requires_a_timezone() -> None:
    with pytest.raises(ValidationError):
        TaskCreate(title="合法标题", deadline_at=datetime(2026, 12, 31, 10, 0))

    task = TaskCreate(title="合法标题", deadline_at=datetime(2026, 12, 31, 10, 0, tzinfo=UTC))
    assert task.deadline_at == datetime(2026, 12, 31, 10, 0, tzinfo=UTC)


def test_task_number_format_example_and_boundaries() -> None:
    assert format_task_number(date(2026, 12, 22), 1) == "TASK-20261222-0001"
    assert format_task_number(date(2026, 12, 22), 9999) == "TASK-20261222-9999"
    for invalid in (0, 10000):
        with pytest.raises(ValueError):
            format_task_number(date(2026, 12, 22), invalid)


def test_task_read_requires_valid_task_number_and_status() -> None:
    now = datetime.now(UTC)
    payload = {
        "id": uuid4(),
        "task_number": "TASK-20261223-0001",
        "title": "读取任务",
        "description": "",
        "priority": 3,
        "project_id": None,
        "parent_task_id": None,
        "department_id": None,
        "deadline_at": None,
        "input_data": {},
        "created_by_id": None,
        "status": TaskStatus.pending,
        "assigned_agent_id": None,
        "workflow_id": None,
        "output_data": {},
        "result_summary": None,
        "retry_count": 0,
        "max_retries": 2,
        "model_call_count": 0,
        "max_model_calls": 10,
        "cost_limit_usd": Decimal("0"),
        "cost_spent_usd": Decimal("0"),
        "extra_data": {},
        "started_at": None,
        "completed_at": None,
        "created_at": now,
        "updated_at": now,
    }

    read = TaskRead.model_validate(payload)
    assert read.status is TaskStatus.pending
    with pytest.raises(ValidationError):
        TaskRead.model_validate({**payload, "task_number": "TASK-INVALID"})
    with pytest.raises(ValidationError):
        TaskRead.model_validate({**payload, "status": "not-a-status"})


def test_task_update_accepts_partial_changes_and_rejects_empty_payload() -> None:
    update = TaskUpdate.model_validate({"status": "analyzing", "priority": 2})
    assert update.status is TaskStatus.analyzing
    assert update.priority == 2
    assert update.model_fields_set == {"status", "priority"}

    with pytest.raises(ValidationError):
        TaskUpdate.model_validate({})
    with pytest.raises(ValidationError):
        TaskUpdate.model_validate({"title": None})
    with pytest.raises(ValidationError):
        TaskUpdate.model_validate({"unknown": "rejected"})
