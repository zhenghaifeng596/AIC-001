from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_company.db.enums import TaskStatus
from ai_company.db.models import Approval, Task, User
from ai_company.schemas.approvals import (
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
    ApprovalRead,
    ApprovalWithdrawRequest,
)
from ai_company.services.tasks import add_task_log, is_media_workflow_task


class ApprovalError(RuntimeError):
    http_status = 409
    code = "approval_error"


class ApprovalUnavailable(ApprovalError):
    http_status = 503
    code = "approval_api_disabled"


class ApprovalNotFound(ApprovalError):
    http_status = 404
    code = "approval_not_found"


class ApprovalForbidden(ApprovalError):
    http_status = 403
    code = "approval_forbidden"


class ApprovalInputError(ApprovalError):
    http_status = 422
    code = "approval_input_invalid"


class ApprovalConflict(ApprovalError):
    http_status = 409
    code = "approval_conflict"


def _is_privileged(user: User) -> bool:
    return user.role in {"founder", "admin"}


def _can_access_task(task: Task, user: User) -> bool:
    return _is_privileged(user) or task.created_by_id == user.id


def _payload_digest(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ApprovalService:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _stored_parts(approval: Approval) -> tuple[dict[str, Any], str, dict[str, Any] | None]:
        raw = approval.payload if isinstance(approval.payload, dict) else {}
        if "operation_payload" in raw:
            operation_payload = raw.get("operation_payload")
            if not isinstance(operation_payload, dict):
                operation_payload = {}
            digest = raw.get("operation_payload_sha256")
            if not isinstance(digest, str):
                digest = _payload_digest(operation_payload)
            consumption = raw.get("consumption")
            return operation_payload, digest, consumption if isinstance(consumption, dict) else None
        # Defensive compatibility for rows created before the wrapper convention.
        return raw, _payload_digest(raw), None

    @staticmethod
    def _consumed(approval: Approval) -> bool:
        return ApprovalService._stored_parts(approval)[2] is not None

    def _read(self, approval: Approval, task: Task) -> ApprovalRead:
        operation_payload, digest, consumption = self._stored_parts(approval)
        return ApprovalRead(
            id=approval.id,
            task_id=approval.task_id,
            operation_type=approval.operation_type,
            summary=approval.summary,
            operation_payload=operation_payload,
            operation_payload_sha256=digest,
            status=approval.status,  # type: ignore[arg-type]
            requested_by_id=approval.requested_by_id,
            approver_id=approval.approver_id,
            decision_note=approval.decision_note,
            requested_at=approval.requested_at,
            decided_at=approval.decided_at,
            expires_at=approval.expires_at,
            consumption=consumption,
            task_status=task.status.value,
        )

    def _get_task(self, task_id: UUID) -> Task:
        task = self.db.get(Task, task_id)
        if task is None:
            raise ApprovalNotFound("关联任务不存在")
        return task

    def _active_conflict(self, task_id: UUID) -> bool:
        rows = list(
            self.db.scalars(
                select(Approval).where(
                    Approval.task_id == task_id,
                    Approval.status.in_(("pending", "approved")),
                )
            ).all()
        )
        return any(not self._consumed(row) for row in rows)

    def create(self, payload: ApprovalCreateRequest, user: User) -> ApprovalRead:
        if payload.expires_at.tzinfo is None:
            raise ApprovalInputError("expires_at 必须包含时区")
        task = self.db.scalar(select(Task).where(Task.id == payload.task_id).with_for_update())
        if task is None:
            raise ApprovalNotFound("关联任务不存在")
        if not _can_access_task(task, user):
            raise ApprovalForbidden("只有任务所有者或创始人/管理员可申请审批")
        if is_media_workflow_task(self.db, task.id):
            raise ApprovalConflict("媒体工作流任务使用其专用审批；本接口不处理媒体审批")
        if task.status != TaskStatus.awaiting_approval:
            raise ApprovalConflict("只有 awaiting_approval 的任务可创建人工审批请求")
        if self._active_conflict(task.id):
            raise ApprovalConflict("该任务已有未决或已批准未消费的审批请求")
        now = datetime.now(UTC)
        if payload.expires_at <= now:
            raise ApprovalInputError("expires_at 必须晚于当前时间")
        digest = _payload_digest(payload.payload)
        stored_payload: dict[str, Any] = {
            "operation_payload": payload.payload,
            "operation_payload_sha256": digest,
            "consumption": None,
        }
        approval = Approval(
            task_id=task.id,
            operation_type=payload.operation_type,
            summary=payload.summary,
            payload=stored_payload,
            status="pending",
            requested_by_id=user.id,
            expires_at=payload.expires_at,
        )
        self.db.add(approval)
        self.db.flush()
        add_task_log(
            self.db,
            task_id=task.id,
            event_type="approval.requested",
            message="已创建人工审批请求，等待 human founder/admin 决定",
            details={
                "approval_id": str(approval.id),
                "operation_type": approval.operation_type,
                "requested_by_id": str(user.id),
                "operation_payload_sha256": digest,
                "expires_at": approval.expires_at.isoformat() if approval.expires_at else None,
            },
        )
        self.db.commit()
        self.db.refresh(approval)
        self.db.refresh(task)
        return self._read(approval, task)

    def _expire_if_due(self, approval: Approval, task: Task) -> bool:
        if approval.status not in {"pending", "approved"} or self._consumed(approval):
            return False
        if approval.expires_at is None:
            return False
        now = datetime.now(UTC)
        expires_at = approval.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at > now:
            return False
        approval.status = "expired"
        raw = dict(approval.payload or {})
        if "operation_payload" not in raw:
            raw = {
                "operation_payload": raw,
                "operation_payload_sha256": _payload_digest(raw),
                "consumption": None,
            }
        raw["expiry"] = {
            "reason": "expired",
            "expired_at": now.isoformat(),
        }
        approval.payload = raw
        if task.status == TaskStatus.awaiting_approval:
            previous = task.status
            task.status = TaskStatus.cancelled
            task.last_error = "人工审批已过期"
            add_task_log(
                self.db,
                task_id=task.id,
                event_type="task.status_changed",
                message="任务因人工审批过期而取消",
                level="warning",
                from_status=previous,
                to_status=TaskStatus.cancelled,
                details={"reason": "approval_expired", "approval_id": str(approval.id)},
            )
        add_task_log(
            self.db,
            task_id=task.id,
            event_type="approval.expired",
            message="人工审批已过期，不得执行受保护操作",
            details={"approval_id": str(approval.id), "expired_at": now.isoformat()},
        )
        return True

    def _load_for_action(
        self,
        approval_id: UUID,
        user: User,
        *,
        require_requester_or_privileged: bool,
        raise_on_expired: bool = True,
        commit_on_expired: bool = True,
    ) -> tuple[Approval, Task]:
        approval_probe = self.db.get(Approval, approval_id)
        if approval_probe is None:
            raise ApprovalNotFound("审批记录不存在")
        if require_requester_or_privileged:
            if not _is_privileged(user) and approval_probe.requested_by_id != user.id:
                raise ApprovalForbidden("只有申请人或创始人/管理员可执行该操作")
        task = self.db.scalar(
            select(Task)
            .where(Task.id == approval_probe.task_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if task is None:
            raise ApprovalNotFound("关联任务不存在")
        if (
            not _is_privileged(user)
            and task.created_by_id != user.id
            and approval_probe.requested_by_id != user.id
        ):
            raise ApprovalForbidden("无权访问该审批关联任务")
        approval = self.db.scalar(
            select(Approval)
            .where(Approval.id == approval_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if approval is None:
            raise ApprovalNotFound("审批记录不存在")
        if self._expire_if_due(approval, task):
            if commit_on_expired:
                self.db.commit()
                self.db.refresh(approval)
                self.db.refresh(task)
            if raise_on_expired:
                raise ApprovalConflict("人工审批已过期")
        return approval, task

    def get(self, approval_id: UUID, user: User) -> ApprovalRead:
        approval, task = self._load_for_action(
            approval_id,
            user,
            require_requester_or_privileged=False,
            raise_on_expired=False,
        )
        return self._read(approval, task)

    def list(
        self,
        user: User,
        *,
        task_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ApprovalRead], int]:
        conditions = []
        if not _is_privileged(user):
            conditions.append(Approval.requested_by_id == user.id)
        if task_id is not None:
            conditions.append(Approval.task_id == task_id)
        if status is not None:
            conditions.append(Approval.status == status)
        total = int(
            self.db.scalar(select(func.count()).select_from(Approval).where(*conditions)) or 0
        )
        rows = list(
            self.db.scalars(
                select(Approval)
                .where(*conditions)
                .order_by(Approval.requested_at.desc(), Approval.id.desc())
                .limit(limit)
                .offset(offset)
            ).all()
        )
        items: list[ApprovalRead] = []
        for approval in rows:
            task = self._get_task(approval.task_id)
            if self._expire_if_due(approval, task):
                self.db.commit()
                self.db.refresh(approval)
                self.db.refresh(task)
            items.append(self._read(approval, task))
        return items, total

    def decide(
        self, approval_id: UUID, payload: ApprovalDecisionRequest, user: User
    ) -> ApprovalRead:
        if not _is_privileged(user):
            raise ApprovalForbidden("只有人类 founder/admin 可以批准或拒绝")
        approval_probe = self.db.get(Approval, approval_id)
        if approval_probe is None:
            raise ApprovalNotFound("审批记录不存在")
        task = self.db.scalar(
            select(Task)
            .where(Task.id == approval_probe.task_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if task is None:
            raise ApprovalNotFound("关联任务不存在")
        approval = self.db.scalar(
            select(Approval)
            .where(Approval.id == approval_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if approval is None:
            raise ApprovalNotFound("审批记录不存在")
        if self._expire_if_due(approval, task):
            self.db.commit()
            raise ApprovalConflict("人工审批已过期")
        if task.status != TaskStatus.awaiting_approval:
            raise ApprovalConflict("任务当前不在 awaiting_approval 状态，不能人工决定")
        if approval.status != "pending":
            raise ApprovalConflict("该审批已有决定或已失效")
        note = (payload.note or "").strip()
        if payload.decision == "reject" and not note:
            raise ApprovalInputError("拒绝必须填写原因")
        now = datetime.now(UTC)
        approval.approver_id = user.id
        approval.decided_at = now
        approval.decision_note = note or None
        if payload.decision == "approve":
            approval.status = "approved"
            add_task_log(
                self.db,
                task_id=task.id,
                event_type="approval.approved",
                message="human founder/admin 已批准；批准不代表已执行受保护操作",
                level="warning",
                details={
                    "approval_id": str(approval.id),
                    "approver_id": str(user.id),
                    "operation_type": approval.operation_type,
                },
            )
        else:
            approval.status = "rejected"
            task.last_error = "人工审批被拒绝"
            previous = task.status
            task.status = TaskStatus.failed
            add_task_log(
                self.db,
                task_id=task.id,
                event_type="task.status_changed",
                message="任务因人工审批拒绝而失败",
                level="error",
                from_status=previous,
                to_status=TaskStatus.failed,
                details={"reason": "human_approval_rejected", "approval_id": str(approval.id)},
            )
            add_task_log(
                self.db,
                task_id=task.id,
                event_type="approval.rejected",
                message="human founder/admin 拒绝了审批请求",
                level="warning",
                details={
                    "approval_id": str(approval.id),
                    "approver_id": str(user.id),
                    "decision_note": note,
                },
            )
        self.db.commit()
        self.db.refresh(approval)
        self.db.refresh(task)
        return self._read(approval, task)

    def withdraw(
        self, approval_id: UUID, payload: ApprovalWithdrawRequest, user: User
    ) -> ApprovalRead:
        approval, task = self._load_for_action(
            approval_id, user, require_requester_or_privileged=True
        )
        if approval.status not in {"pending", "approved"} or self._consumed(approval):
            raise ApprovalConflict("该审批不可撤回（已决定、已过期、已撤回或已消费）")
        if task.status != TaskStatus.awaiting_approval:
            raise ApprovalConflict("任务当前不在 awaiting_approval 状态，不能撤回审批")
        now = datetime.now(UTC)
        approval.status = "cancelled"
        raw = dict(approval.payload or {})
        if "operation_payload" not in raw:
            raw = {
                "operation_payload": raw,
                "operation_payload_sha256": _payload_digest(raw),
                "consumption": None,
            }
        raw["withdrawal"] = {
            "reason_code": "withdrawn",
            "note": (payload.note or "").strip() or None,
            "withdrawn_by_id": str(user.id),
            "withdrawn_at": now.isoformat(),
        }
        approval.payload = raw
        task.last_error = "人工审批已撤回"
        previous = task.status
        task.status = TaskStatus.cancelled
        add_task_log(
            self.db,
            task_id=task.id,
            event_type="task.status_changed",
            message="任务因人工审批撤回而取消",
            level="warning",
            from_status=previous,
            to_status=TaskStatus.cancelled,
            details={"reason": "approval_withdrawn", "approval_id": str(approval.id)},
        )
        add_task_log(
            self.db,
            task_id=task.id,
            event_type="approval.withdrawn",
            message="人工审批已由申请人/管理员撤回",
            details={"approval_id": str(approval.id), "withdrawn_by_id": str(user.id)},
        )
        self.db.commit()
        self.db.refresh(approval)
        self.db.refresh(task)
        return self._read(approval, task)

    def consume(
        self,
        approval_id: UUID,
        *,
        actor: User,
        task_id: UUID,
        operation_type: str,
        operation_payload: dict[str, Any],
    ) -> ApprovalRead:
        """Internal gate for a protected operation. No public consume endpoint.

        The protected operation implementation must call this method inside the
        same transaction as its real action.  This method validates and marks
        one approved, unexpired, unconsumed approval as consumed exactly once.
        It deliberately never commits or rolls back: the caller must commit
        only after the protected operation succeeds, or roll back the whole
        transaction (including the consumption marker and its TaskLog) when the
        protected operation fails.
        """

        approval, task = self._load_for_action(
            approval_id,
            actor,
            require_requester_or_privileged=False,
            commit_on_expired=False,
        )
        if approval.task_id != task_id:
            raise ApprovalConflict("审批与任务不匹配")
        if approval.operation_type != operation_type:
            raise ApprovalConflict("审批操作类型不匹配")
        if task.status != TaskStatus.awaiting_approval:
            raise ApprovalConflict("任务当前不在 awaiting_approval 状态")
        if approval.status != "approved":
            raise ApprovalConflict("只有已批准且未过期的审批可以消费")
        if self._consumed(approval):
            raise ApprovalConflict("该审批已被消费，不得重复执行")
        stored_payload, digest, _ = self._stored_parts(approval)
        if _payload_digest(operation_payload) != digest:
            raise ApprovalConflict("受保护操作的 payload 与审批不一致")
        if approval.approver_id is None:
            raise ApprovalConflict("审批缺少人类审批人")
        approver = self.db.get(User, approval.approver_id)
        if approver is None or not _is_privileged(approver):
            raise ApprovalConflict("审批人必须为 founder/admin")
        now = datetime.now(UTC)
        raw = dict(approval.payload or {})
        if "operation_payload" not in raw:
            raw = {
                "operation_payload": stored_payload,
                "operation_payload_sha256": digest,
                "consumption": None,
            }
        raw["consumption"] = {
            "consumed_at": now.isoformat(),
            "consumed_by_user_id": str(actor.id),
            "operation_payload_sha256": digest,
        }
        approval.payload = raw
        add_task_log(
            self.db,
            task_id=task.id,
            event_type="approval.consumed",
            message="人工审批已被一次性消费；受保护操作需在同一事务中执行",
            level="warning",
            details={
                "approval_id": str(approval.id),
                "consumed_by_user_id": str(actor.id),
                "operation_type": operation_type,
                "operation_payload_sha256": digest,
            },
        )
        # Make the consumption marker and TaskLog visible to the caller's
        # transaction without ending it.  The protected operation and its
        # commit/rollback remain the caller's responsibility.
        self.db.flush()
        return self._read(approval, task)
