from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent))
import test_approvals_api as ta
import test_manager_api as tm
from ai_company.db.enums import TaskStatus
from ai_company.db.models import Approval, Task, TaskLog, User
from ai_company.schemas.approvals import ApprovalDecisionRequest
from ai_company.services.approvals import (
    ApprovalConflict,
    ApprovalForbidden,
    ApprovalService,
)
from ai_company.services.tasks import add_task_log

TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="需要已迁移的隔离 PostgreSQL 测试库",
    ),
]

OPERATION_TYPE = ta.OPERATION_TYPE
OPERATION_PAYLOAD = ta.OPERATION_PAYLOAD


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


def _actor(session: Session, email: str = tm.FOUNDER["email"]) -> User:
    user = session.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


def _pending_approval(client, headers, engine: Engine) -> tuple[dict, dict]:
    task = ta._awaiting_task(client, headers, engine)
    approval = ta._create_approval(client, headers, task)
    return task, approval


def _approved_approval(client, headers, engine: Engine) -> tuple[dict, dict]:
    task, approval = _pending_approval(client, headers, engine)
    approved = client.post(
        f"{tm.API}/approvals/{approval['id']}/decision",
        headers=headers,
        json={"decision": "approve", "note": "approved for atomicity test"},
    )
    assert approved.status_code == 200, approved.text
    return task, approval


def _event_types(session: Session, task_id: UUID) -> list[str]:
    return list(
        session.scalars(
            select(TaskLog.event_type).where(TaskLog.task_id == task_id).order_by(TaskLog.id.asc())
        ).all()
    )


def _simulate_protected_operation(session: Session, task_id: UUID, event_type: str) -> None:
    add_task_log(
        session,
        task_id=task_id,
        event_type=event_type,
        message="仅用于事务原子性测试的模拟受保护操作标记",
        details={"test_only": True},
    )


def _consume(service: ApprovalService, approval_id: UUID, task_id: UUID, actor: User):
    return service.consume(
        approval_id,
        actor=actor,
        task_id=task_id,
        operation_type=OPERATION_TYPE,
        operation_payload=OPERATION_PAYLOAD,
    )


def test_consume_rolls_back_with_failed_protected_operation_and_can_be_retried(
    api_engine: Engine,
) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        task, approval = _approved_approval(client, headers, api_engine)
        approval_id = UUID(approval["id"])
        task_id = UUID(task["id"])

        commits: list[object] = []

        def _on_commit(session: Session) -> None:
            commits.append(session)

        with Session(api_engine) as session:
            actor = _actor(session)
            event.listen(session, "after_commit", _on_commit)
            try:
                consumed = _consume(ApprovalService(session), approval_id, task_id, actor)
                assert consumed.consumption is not None
                assert commits == []
            finally:
                event.remove(session, "after_commit", _on_commit)
            _simulate_protected_operation(session, task_id, "protected_operation.simulated_failure")
            try:
                raise RuntimeError("simulated protected operation failed")
            except RuntimeError:
                session.rollback()

        with Session(api_engine) as session:
            row = session.get(Approval, approval_id)
            assert row is not None
            assert row.status == "approved"
            assert ApprovalService._consumed(row) is False
            events = _event_types(session, task_id)
            assert "approval.consumed" not in events
            assert "protected_operation.simulated_failure" not in events

        with Session(api_engine) as session:
            actor = _actor(session)
            consumed = _consume(ApprovalService(session), approval_id, task_id, actor)
            assert consumed.consumption is not None
            session.commit()

        with Session(api_engine) as session:
            row = session.get(Approval, approval_id)
            assert row is not None
            assert ApprovalService._consumed(row) is True
            events = _event_types(session, task_id)
            assert events.count("approval.consumed") == 1
            assert "protected_operation.simulated_failure" not in events


def test_consume_is_visible_only_after_caller_commits(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        task, approval = _approved_approval(client, headers, api_engine)
        approval_id = UUID(approval["id"])
        task_id = UUID(task["id"])

        with Session(api_engine) as writer:
            actor = _actor(writer)
            consumed = _consume(ApprovalService(writer), approval_id, task_id, actor)
            assert consumed.consumption is not None
            _simulate_protected_operation(writer, task_id, "protected_operation.simulated_success")
            with Session(api_engine) as reader:
                row = reader.get(Approval, approval_id)
                assert row is not None
                assert ApprovalService._consumed(row) is False
                events = _event_types(reader, task_id)
                assert "approval.consumed" not in events
                assert "protected_operation.simulated_success" not in events
            writer.commit()

        with Session(api_engine) as reader:
            row = reader.get(Approval, approval_id)
            assert row is not None
            assert ApprovalService._consumed(row) is True
            events = _event_types(reader, task_id)
            assert events.count("approval.consumed") == 1
            assert events.count("protected_operation.simulated_success") == 1


def test_consume_rejects_expired_withdrawn_and_rejected_approvals(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)

        expired_task, expired = _approved_approval(client, headers, api_engine)
        with Session(api_engine) as session:
            row = session.get(Approval, UUID(expired["id"]))
            assert row is not None
            row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            session.commit()
        expired_commits: list[object] = []

        def _on_expired_commit(session: Session) -> None:
            expired_commits.append(session)

        with Session(api_engine) as session:
            actor = _actor(session)
            event.listen(session, "after_commit", _on_expired_commit)
            try:
                with pytest.raises(ApprovalConflict, match="过期"):
                    _consume(
                        ApprovalService(session),
                        UUID(expired["id"]),
                        UUID(expired_task["id"]),
                        actor,
                    )
                assert expired_commits == []
            finally:
                event.remove(session, "after_commit", _on_expired_commit)
            session.rollback()
        with Session(api_engine) as session:
            row = session.get(Approval, UUID(expired["id"]))
            assert row is not None and row.status == "approved"
            assert ApprovalService._consumed(row) is False
            task_row = session.get(Task, UUID(expired_task["id"]))
            assert task_row is not None and task_row.status == TaskStatus.awaiting_approval
            events = _event_types(session, UUID(expired_task["id"]))
            assert "approval.consumed" not in events
            assert "approval.expired" not in events

        withdrawn_task, withdrawn = _approved_approval(client, headers, api_engine)
        revoked = client.post(
            f"{tm.API}/approvals/{withdrawn['id']}/withdraw",
            headers=headers,
            json={"note": "withdrawn for atomicity test"},
        )
        assert revoked.status_code == 200, revoked.text
        with Session(api_engine) as session:
            actor = _actor(session)
            with pytest.raises(ApprovalConflict):
                _consume(
                    ApprovalService(session),
                    UUID(withdrawn["id"]),
                    UUID(withdrawn_task["id"]),
                    actor,
                )
            session.rollback()

        rejected_task, rejected = _pending_approval(client, headers, api_engine)
        rejected_response = client.post(
            f"{tm.API}/approvals/{rejected['id']}/decision",
            headers=headers,
            json={"decision": "reject", "note": "rejected for atomicity test"},
        )
        assert rejected_response.status_code == 200, rejected_response.text
        with Session(api_engine) as session:
            actor = _actor(session)
            with pytest.raises(ApprovalConflict):
                _consume(
                    ApprovalService(session),
                    UUID(rejected["id"]),
                    UUID(rejected_task["id"]),
                    actor,
                )
            session.rollback()


def test_non_privileged_user_cannot_approve(api_engine: Engine) -> None:
    tm._seed(api_engine)
    with tm._client([], t2_runtime_enabled=True) as (client, _):
        _, headers = tm._bootstrap(client)
        tm._create_member(client, headers)
        task = ta._awaiting_task(client, headers, api_engine)
        approval = ta._create_approval(client, headers, task)
        with Session(api_engine) as session:
            member = _actor(session, tm.MEMBER["email"])
            with pytest.raises(ApprovalForbidden):
                ApprovalService(session).decide(
                    UUID(approval["id"]),
                    ApprovalDecisionRequest(decision="approve", note="not allowed"),
                    member,
                )
            session.rollback()
        with Session(api_engine) as session:
            row = session.get(Approval, UUID(approval["id"]))
            assert row is not None and row.status == "pending"
            task_row = session.get(Task, UUID(task["id"]))
            assert task_row is not None and task_row.status == TaskStatus.awaiting_approval
