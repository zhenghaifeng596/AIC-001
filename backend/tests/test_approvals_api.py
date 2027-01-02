from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import UUID

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import test_manager_api as tm
from ai_company.db.enums import TaskStatus
from ai_company.db.models import Approval, Task, TaskLog, User
from ai_company.services.approvals import ApprovalConflict, ApprovalService

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

OPERATION_TYPE = "technology_center.protected_test_operation"
OPERATION_PAYLOAD = {"scope": "isolated-test", "operation": "create-marker"}


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    with api_engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {', '.join(tm.DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
        )
    try:
        yield
    finally:
        with api_engine.begin() as connection:
            connection.execute(
                text(f"TRUNCATE TABLE {', '.join(tm.DOMAIN_TABLES)} RESTART IDENTITY CASCADE")
            )


def _awaiting_task(client, headers, engine: Engine) -> dict:
    created = client.post(
        f"{tm.API}/tasks",
        headers=headers,
        json={
            "title": "T2人工审批隔离测试任务",
            "description": "只用于测试人工审批状态机，不执行生产操作。",
            "priority": 2,
            "input_data": {"purpose": "approval-api-test"},
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    with Session(engine) as session:
        row = session.get(Task, UUID(task["id"]))
        assert row is not None
        row.status = TaskStatus.awaiting_approval
        session.commit()
    return task


def _create_approval(client, headers, task: dict, *, minutes: int = 10) -> dict:
    expires_at = (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat()
    response = client.post(
        f"{tm.API}/approvals",
        headers=headers,
        json={
            "task_id": task["id"],
            "operation_type": OPERATION_TYPE,
            "summary": "批准一个仅用于隔离测试的保护操作",
            "payload": OPERATION_PAYLOAD,
            "expires_at": expires_at,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _founder_user(engine: Engine) -> User:
    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == tm.FOUNDER["email"]))
        assert user is not None
        return user


def test_approval_lifecycle_requires_human_founder_and_stays_pending_until_execution(
    api_engine: Engine,
) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        founder, headers = tm._bootstrap(client)
        member_headers = tm._create_member(client, headers)
        task = _awaiting_task(client, headers, api_engine)
        approval = _create_approval(client, headers, task)
        assert approval["status"] == "pending"
        assert approval["requested_by_id"] == founder["id"]
        assert approval["operation_payload"] == OPERATION_PAYLOAD

        assert approval["id"]
        assert (
            client.post(
                f"{tm.API}/approvals/{approval['id']}/decision",
                headers=member_headers,
                json={"decision": "approve", "note": "not allowed"},
            ).status_code
            == 403
        )
        with Session(api_engine) as session:
            row = session.get(Approval, UUID(approval["id"]))
            assert row is not None and row.status == "pending"

        approved = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "founder approved in isolated test"},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        assert approved.json()["approver_id"] == founder["id"]
        assert approved.json()["task_status"] == "awaiting_approval"

        with Session(api_engine) as session:
            task_row = session.get(Task, UUID(task["id"]))
            assert task_row is not None and task_row.status == TaskStatus.awaiting_approval
            assert session.scalar(select(func.count()).select_from(Approval)) == 1
            events = set(
                session.scalars(
                    select(TaskLog.event_type).where(TaskLog.task_id == UUID(task["id"]))
                ).all()
            )
            assert "approval.requested" in events
            assert "approval.approved" in events

        duplicate = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "reject", "note": "late change"},
        )
        assert duplicate.status_code == 409


def test_reject_marks_task_failed_and_blocks_execution(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        task = _awaiting_task(client, headers, api_engine)
        approval = _create_approval(client, headers, task)
        no_note = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "reject"},
        )
        assert no_note.status_code == 422
        rejected = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "reject", "note": "isolated test rejection"},
        )
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["status"] == "rejected"
        assert rejected.json()["task_status"] == "failed"
        with Session(api_engine) as session:
            actor = session.scalar(select(User).where(User.email == tm.FOUNDER["email"]))
            assert actor is not None
            service = ApprovalService(session)
            with pytest.raises(ApprovalConflict):
                service.consume(
                    UUID(approval["id"]),
                    actor=actor,
                    task_id=UUID(task["id"]),
                    operation_type=OPERATION_TYPE,
                    operation_payload=OPERATION_PAYLOAD,
                )


def test_withdraw_cancels_task_and_approved_but_unconsumed_can_be_revoked(
    api_engine: Engine,
) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        first_task = _awaiting_task(client, headers, api_engine)
        first = _create_approval(client, headers, first_task)
        withdrawn = client.post(
            f"{tm.API}/approvals/{first['id']}/withdraw",
            headers=headers,
            json={"note": "requester withdrew"},
        )
        assert withdrawn.status_code == 200, withdrawn.text
        assert withdrawn.json()["status"] == "cancelled"
        assert withdrawn.json()["task_status"] == "cancelled"
        late_decision = client.post(
            f"{tm.API}/approvals/{first['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "too late"},
        )
        assert late_decision.status_code == 409

        second_task = _awaiting_task(client, headers, api_engine)
        second = _create_approval(client, headers, second_task)
        approved = client.post(
            f"{tm.API}/approvals/{second['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "approve before execution"},
        )
        assert approved.status_code == 200
        revoked = client.post(
            f"{tm.API}/approvals/{second['id']}/withdraw",
            headers=headers,
            json={"note": "withdraw approved but unconsumed"},
        )
        assert revoked.status_code == 200, revoked.text
        assert revoked.json()["status"] == "cancelled"
        assert revoked.json()["task_status"] == "cancelled"


def test_expired_approval_cannot_be_used_and_is_reported_as_expired(
    api_engine: Engine,
) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        task = _awaiting_task(client, headers, api_engine)
        approval = _create_approval(client, headers, task)
        with Session(api_engine) as session:
            row = session.get(Approval, UUID(approval["id"]))
            assert row is not None
            row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            session.commit()
        read = client.get(f"{tm.API}/approvals/{approval['id']}", headers=headers)
        assert read.status_code == 200, read.text
        assert read.json()["status"] == "expired"
        assert read.json()["task_status"] == "cancelled"
        decision = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "expired"},
        )
        assert decision.status_code == 409


def test_consume_is_single_use_and_checks_payload_and_concurrency(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        task = _awaiting_task(client, headers, api_engine)
        approval = _create_approval(client, headers, task)
        approved = client.post(
            f"{tm.API}/approvals/{approval['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "approved for isolated gate test"},
        )
        assert approved.status_code == 200, approved.text
        approval_id = UUID(approval["id"])
        task_id = UUID(task["id"])
        with Session(api_engine) as session:
            actor = session.scalar(select(User).where(User.email == tm.FOUNDER["email"]))
            assert actor is not None
            with pytest.raises(ApprovalConflict, match="payload"):
                ApprovalService(session).consume(
                    approval_id,
                    actor=actor,
                    task_id=task_id,
                    operation_type=OPERATION_TYPE,
                    operation_payload={"scope": "different"},
                )
            consumed = ApprovalService(session).consume(
                approval_id,
                actor=actor,
                task_id=task_id,
                operation_type=OPERATION_TYPE,
                operation_payload=OPERATION_PAYLOAD,
            )
            assert consumed.consumption is not None
            with pytest.raises(ApprovalConflict, match="消费"):
                ApprovalService(session).consume(
                    approval_id,
                    actor=actor,
                    task_id=task_id,
                    operation_type=OPERATION_TYPE,
                    operation_payload=OPERATION_PAYLOAD,
                )
            session.commit()

        with Session(api_engine) as session:
            actor = session.scalar(select(User).where(User.email == tm.FOUNDER["email"]))
            assert actor is not None
            with pytest.raises(ApprovalConflict, match="消费"):
                ApprovalService(session).consume(
                    approval_id,
                    actor=actor,
                    task_id=task_id,
                    operation_type=OPERATION_TYPE,
                    operation_payload=OPERATION_PAYLOAD,
                )
            session.rollback()

        second_task = _awaiting_task(client, headers, api_engine)
        second = _create_approval(client, headers, second_task)
        second_approved = client.post(
            f"{tm.API}/approvals/{second['id']}/decision",
            headers=headers,
            json={"decision": "approve", "note": "concurrency test"},
        )
        assert second_approved.status_code == 200
        barrier = Barrier(2)

        def worker() -> str:
            with Session(api_engine) as session:
                actor = session.scalar(select(User).where(User.email == tm.FOUNDER["email"]))
                assert actor is not None
                barrier.wait(timeout=10)
                try:
                    ApprovalService(session).consume(
                        UUID(second["id"]),
                        actor=actor,
                        task_id=UUID(second_task["id"]),
                        operation_type=OPERATION_TYPE,
                        operation_payload=OPERATION_PAYLOAD,
                    )
                    session.commit()
                    return "consumed"
                except ApprovalConflict:
                    session.rollback()
                    return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker), executor.submit(worker)]
            results = sorted(future.result(timeout=30) for future in futures)
        assert results == ["conflict", "consumed"]
