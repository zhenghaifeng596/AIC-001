"""A4 application-level daily model budget guard (CNY).

This is a bounded pre-authorization ledger, not a guarantee about external
provider invoices. It deliberately fails closed on ambiguous provider errors,
invalid configuration, stale reservations and ledger inconsistencies.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.models import (
    ModelBudgetAdjustment,
    ModelBudgetDay,
    ModelBudgetReservation,
    Task,
    User,
)
from ai_company.llm.base import ModelProvider, ModelRequest
from ai_company.llm.pricing import estimate_request_max_cost_usd

MONEY_QUANTUM = Decimal("0.000001")
RATE_QUANTUM = Decimal("0.00000001")
BUDGET_TIMEZONE = ZoneInfo("Asia/Shanghai")
LEGAL_DAILY_CAP_CNY = Decimal("100.000000")
ALLOWED_CALL_SITES = frozenset(
    {"manager_plan", "manager_summary", "specialist_run", "quality_review"}
)


class ModelBudgetError(RuntimeError):
    """Base error for the A4 budget gate."""

    code = "model_budget_error"
    http_status = 503


class ModelBudgetLimitExceeded(ModelBudgetError):
    code = "daily_model_budget_exceeded"
    http_status = 429

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.retry_after_seconds: int | None = None


class ModelBudgetBlocked(ModelBudgetError):
    code = "model_daily_budget_blocked"
    http_status = 429


class ModelBudgetUnavailable(ModelBudgetError):
    code = "model_budget_unavailable"
    http_status = 503


def _ceil_money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(MONEY_QUANTUM, rounding=ROUND_CEILING)


def _ceil_rate(value: Decimal) -> Decimal:
    return Decimal(value).quantize(RATE_QUANTUM, rounding=ROUND_CEILING)


def _validate_now(now: datetime) -> datetime:
    if now.tzinfo is None:
        raise ModelBudgetUnavailable("budget clock must be timezone-aware")
    return now.astimezone(UTC)


def budget_day_for(now: datetime) -> date:
    return _validate_now(now).astimezone(BUDGET_TIMEZONE).date()


def _seconds_until_next_budget_day(now: datetime) -> int:
    local = _validate_now(now).astimezone(BUDGET_TIMEZONE)
    next_local_date = local.date() + timedelta(days=1)
    next_midnight = datetime.combine(next_local_date, time.min, tzinfo=BUDGET_TIMEZONE)
    return max(1, math.ceil((next_midnight - local).total_seconds()))


def _guard_fx_rate(settings: Settings) -> Decimal:
    rate = Decimal(settings.model_budget_fx_reference_cny_per_usd) * (
        Decimal("1") + Decimal(settings.model_budget_fx_buffer_ratio)
    )
    rate = _ceil_rate(rate)
    if rate <= 0:
        raise ModelBudgetUnavailable("invalid model budget FX reference")
    return rate


def _request_fingerprint(request: ModelRequest) -> str:
    payload: dict[str, Any] = {
        "model": request.model,
        "messages": [
            {"role": message.role, "content": message.content} for message in request.messages
        ],
        "max_output_tokens": request.max_output_tokens,
        "temperature": str(request.temperature),
        "json_mode": request.json_mode,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _validated_request(request: ModelRequest, settings: Settings, call_site: str) -> None:
    if call_site not in ALLOWED_CALL_SITES:
        raise ModelBudgetUnavailable(f"unsupported paid model call site: {call_site}")
    if call_site.startswith("manager_"):
        input_limit = settings.manager_max_input_chars
        output_limit = settings.manager_max_output_tokens
    else:
        input_limit = settings.specialist_max_input_chars
        output_limit = settings.specialist_max_output_tokens
    if sum(len(message.content) for message in request.messages) > input_limit:
        raise ModelBudgetUnavailable("model request exceeds the configured input limit")
    if request.max_output_tokens <= 0 or request.max_output_tokens > output_limit:
        raise ModelBudgetUnavailable("model request exceeds the configured output-token limit")


def _ensure_day_locked(
    db: Session, *, day: date, settings: Settings, now: datetime
) -> ModelBudgetDay:
    configured = Decimal(settings.model_daily_budget_cny)
    if configured <= 0 or configured > LEGAL_DAILY_CAP_CNY:
        raise ModelBudgetUnavailable("daily model budget configuration is invalid")
    effective_limit = min(configured, LEGAL_DAILY_CAP_CNY)
    db.execute(
        pg_insert(ModelBudgetDay)
        .values(budget_day=day, limit_cny=effective_limit, created_at=now)
        .on_conflict_do_nothing(index_elements=[ModelBudgetDay.budget_day])
    )
    row = db.scalar(
        select(ModelBudgetDay).where(ModelBudgetDay.budget_day == day).with_for_update()
    )
    if row is None:
        raise ModelBudgetUnavailable("model budget day could not be created")
    if row.limit_cny > effective_limit:
        # A lower current policy tightens the existing day; it never raises it.
        row.limit_cny = effective_limit
    return row


def _stale_seconds(settings: Settings) -> int:
    return max(120, int(2 * settings.manager_timeout_seconds + 30))


def _usage_breakdown(db: Session, *, day: date) -> dict[str, Decimal | int]:
    def numeric_sum(expression: Any, condition: Any) -> Decimal:
        value = db.scalar(select(func.coalesce(func.sum(expression), 0)).where(condition))
        return Decimal(str(value or 0))

    held = numeric_sum(
        ModelBudgetReservation.reserved_cny,
        (ModelBudgetReservation.budget_day == day) & (ModelBudgetReservation.state == "held"),
    )
    settled = numeric_sum(
        ModelBudgetReservation.actual_cny,
        (ModelBudgetReservation.budget_day == day) & (ModelBudgetReservation.state == "settled"),
    )
    unreconciled_exposure = db.scalar(
        select(
            func.coalesce(
                func.sum(
                    func.greatest(
                        ModelBudgetReservation.reserved_cny,
                        func.coalesce(ModelBudgetReservation.actual_cny, 0),
                    )
                ),
                0,
            )
        ).where(
            ModelBudgetReservation.budget_day == day,
            ModelBudgetReservation.state == "unreconciled",
        )
    )
    unreconciled = Decimal(str(unreconciled_exposure or 0))
    adjustments = numeric_sum(
        ModelBudgetAdjustment.amount_cny,
        ModelBudgetAdjustment.budget_day == day,
    )
    unreconciled_count = int(
        db.scalar(
            select(func.count())
            .select_from(ModelBudgetReservation)
            .where(
                ModelBudgetReservation.budget_day == day,
                ModelBudgetReservation.state == "unreconciled",
            )
        )
        or 0
    )
    return {
        "held_cny": held,
        "settled_cny": settled,
        "unreconciled_cny": unreconciled,
        "adjustments_cny": adjustments,
        "unreconciled_count": unreconciled_count,
    }


def _unresolved_counts(
    db: Session, *, day: date, settings: Settings, now: datetime
) -> tuple[int, int]:
    stale_before = _validate_now(now) - timedelta(seconds=_stale_seconds(settings))
    unresolved = int(
        db.scalar(
            select(func.count())
            .select_from(ModelBudgetReservation)
            .where(
                ModelBudgetReservation.budget_day == day,
                ModelBudgetReservation.state == "unreconciled",
            )
        )
        or 0
    )
    stale_held = int(
        db.scalar(
            select(func.count())
            .select_from(ModelBudgetReservation)
            .where(
                ModelBudgetReservation.budget_day == day,
                ModelBudgetReservation.state == "held",
                ModelBudgetReservation.created_at < stale_before,
            )
        )
        or 0
    )
    return unresolved, stale_held


def _used_total(breakdown: dict[str, Decimal | int]) -> Decimal:
    return (
        Decimal(str(breakdown["held_cny"]))
        + Decimal(str(breakdown["settled_cny"]))
        + Decimal(str(breakdown["unreconciled_cny"]))
        + Decimal(str(breakdown["adjustments_cny"]))
    )


def reserve_model_call(
    db: Session,
    *,
    settings: Settings,
    task: Task,
    actor_id: UUID | None,
    call_site: str,
    provider_name: str,
    request: ModelRequest,
    now: datetime | None = None,
) -> ModelBudgetReservation:
    """Acquire the daily budget lock and persist one held reservation.

    The caller must already hold the Task row lock, must commit this reservation
    together with its pre-call Task state, and only then may it call the
    provider.  This function never commits and never calls the provider.
    """

    if not settings.model_live_calls_enabled:
        raise ModelBudgetUnavailable("model live calls are disabled")
    _validated_request(request, settings, call_site)
    now_utc = _validate_now(now or datetime.now(UTC))
    day = budget_day_for(now_utc)
    rate = _guard_fx_rate(settings)

    try:
        estimate_usd = estimate_request_max_cost_usd(
            request.model,
            [message.content for message in request.messages],
            max_output_tokens=request.max_output_tokens,
        )
    except ValueError as exc:
        raise ModelBudgetUnavailable(f"model budget estimation unavailable: {exc}") from exc

    estimate_buffer = Decimal("1") + Decimal(settings.model_budget_estimate_buffer_ratio)
    buffered_usd = _ceil_money(Decimal(estimate_usd) * estimate_buffer)
    reserved_cny = _ceil_money(buffered_usd * rate)
    if reserved_cny <= 0:
        raise ModelBudgetUnavailable("model request reservation is not positive")

    day_row = _ensure_day_locked(db, day=day, settings=settings, now=now_utc)
    unresolved, stale_held = _unresolved_counts(db, day=day, settings=settings, now=now_utc)
    if unresolved or stale_held:
        raise ModelBudgetBlocked("存在未结算或陈旧的模型费用预留，当日新调用已阻断，等待创始人核对")

    breakdown = _usage_breakdown(db, day=day)
    used = _used_total(breakdown)
    effective_limit = min(Decimal(day_row.limit_cny), LEGAL_DAILY_CAP_CNY)
    if used + reserved_cny > effective_limit:
        error = ModelBudgetLimitExceeded(
            f"每日模型预算不足：已用/占用¥{used}，本次需预留¥{reserved_cny}，"
            f"当日上限¥{effective_limit}"
        )
        error.retry_after_seconds = _seconds_until_next_budget_day(now_utc)
        raise error

    reservation = ModelBudgetReservation(
        budget_day=day,
        task_id=task.id,
        actor_user_id=actor_id,
        call_site=call_site,
        provider=provider_name,
        model_name=request.model,
        request_fingerprint_sha256=_request_fingerprint(request),
        reserved_usd=buffered_usd,
        reserved_cny=reserved_cny,
        fx_rate_cny_per_usd=rate,
        state="held",
        created_at=now_utc,
    )
    db.add(reservation)
    db.flush()
    return reservation


def _lock_task_day_reservation(
    db: Session,
    *,
    task_id: UUID | None,
    day: date,
    reservation_id: UUID,
) -> ModelBudgetReservation:
    # Strict global lock order for call flows: Task -> budget day -> reservation.
    if task_id is not None:
        db.execute(select(Task.id).where(Task.id == task_id).with_for_update())
    db.execute(
        select(ModelBudgetDay.budget_day).where(ModelBudgetDay.budget_day == day).with_for_update()
    )
    row = db.scalar(
        select(ModelBudgetReservation)
        .where(ModelBudgetReservation.id == reservation_id)
        .with_for_update()
    )
    if row is None:
        raise ModelBudgetUnavailable("model budget reservation does not exist")
    return row


def invoke_provider_with_budget(
    db: Session,
    *,
    reservation: ModelBudgetReservation,
    task: Task,
    provider: ModelProvider,
    request: ModelRequest,
) -> Any:
    """The single production gate that invokes a paid ModelProvider."""

    if reservation.state != "held":
        raise ModelBudgetBlocked("模型调用没有可用的held预留")
    if reservation.request_fingerprint_sha256 != _request_fingerprint(request):
        raise ModelBudgetUnavailable("模型请求与预留指纹不一致")
    if reservation.task_id != task.id:
        raise ModelBudgetUnavailable("模型预留与任务不一致")
    try:
        return provider.generate(request)
    except Exception as exc:
        # We cannot prove a failed/timed-out provider request was free. Keep the
        # worst-case reservation and block the day until a founder reconciles.
        try:
            row = _lock_task_day_reservation(
                db,
                task_id=task.id,
                day=reservation.budget_day,
                reservation_id=reservation.id,
            )
            if row.state == "held":
                row.state = "unreconciled"
                row.unreconciled_at = datetime.now(UTC)
                row.resolution_note = f"provider_error:{type(exc).__name__}"[:2000]
        except Exception:
            # Never mask the original paid-call exception by marking it settled
            # or releasing; the previously committed held reservation remains.
            pass
        raise


def settle_reserved_call(
    db: Session,
    *,
    reservation: ModelBudgetReservation,
    task: Task,
    actual_usd: Decimal,
    model_usage_id: UUID,
    now: datetime | None = None,
) -> ModelBudgetReservation:
    """Settle one held reservation from a completed provider usage response."""

    now_utc = _validate_now(now or datetime.now(UTC))
    row = _lock_task_day_reservation(
        db,
        task_id=task.id,
        day=reservation.budget_day,
        reservation_id=reservation.id,
    )
    if row.state != "held":
        raise ModelBudgetUnavailable("模型预留已不是held，不能重复结算")
    if row.model_usage_id is not None:
        raise ModelBudgetUnavailable("模型预留已关联usage，不能重复结算")
    actual_usd = _ceil_money(Decimal(actual_usd))
    actual_cny = _ceil_money(actual_usd * Decimal(row.fx_rate_cny_per_usd))
    row.actual_usd = actual_usd
    row.actual_cny = actual_cny
    row.model_usage_id = model_usage_id
    if actual_cny <= Decimal(row.reserved_cny):
        row.state = "settled"
        row.settled_at = now_utc
    else:
        row.state = "unreconciled"
        row.unreconciled_at = now_utc
        row.resolution_note = "actual_over_reserve"
    db.flush()
    return row


def day_budget_report(
    db: Session, *, budget_day: date, settings: Settings, now: datetime | None = None
) -> dict[str, Any]:
    now_utc = _validate_now(now or datetime.now(UTC))
    day_row = db.get(ModelBudgetDay, budget_day)
    breakdown = _usage_breakdown(db, day=budget_day)
    used = _used_total(breakdown)
    if day_row is None:
        effective_limit = min(Decimal(settings.model_daily_budget_cny), LEGAL_DAILY_CAP_CNY)
    else:
        effective_limit = min(Decimal(day_row.limit_cny), LEGAL_DAILY_CAP_CNY)
    unresolved, stale_held = _unresolved_counts(db, day=budget_day, settings=settings, now=now_utc)
    blocked = unresolved > 0 or stale_held > 0 or used > effective_limit
    unresolved_rows = list(
        db.scalars(
            select(ModelBudgetReservation)
            .where(
                ModelBudgetReservation.budget_day == budget_day,
                ModelBudgetReservation.state.in_(("held", "unreconciled")),
            )
            .order_by(ModelBudgetReservation.created_at)
        ).all()
    )
    return {
        "budget_day": budget_day.isoformat(),
        "limit_cny": str(effective_limit),
        "used_cny": str(used),
        "available_cny": str(max(Decimal("0"), effective_limit - used)),
        **{key: str(value) for key, value in breakdown.items() if key.endswith("_cny")},
        "unresolved_count": unresolved + stale_held,
        "blocked": blocked,
        "unresolved": [
            {
                "id": str(item.id),
                "task_id": str(item.task_id) if item.task_id else None,
                "call_site": item.call_site,
                "state": item.state,
                "reserved_cny": str(item.reserved_cny),
                "actual_cny": str(item.actual_cny) if item.actual_cny is not None else None,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in unresolved_rows
        ],
    }


def reconcile_reservation(
    db: Session,
    *,
    reservation_id: UUID,
    actor: User,
    action: str,
    actual_usd: Decimal | None,
    reason: str,
    evidence_ref: str,
    now: datetime | None = None,
) -> ModelBudgetReservation:
    """Founder-only manual resolution of an unclear/stale reservation."""

    if actor.role != "founder":
        raise ModelBudgetBlocked("仅创始人可以核对模型费用预留")
    now_utc = _validate_now(now or datetime.now(UTC))
    before = db.get(ModelBudgetReservation, reservation_id)
    if before is None:
        raise ModelBudgetUnavailable("model budget reservation does not exist")
    day = before.budget_day
    # Lock day before reservation; no Task lock is required for reconciliation.
    db.execute(
        select(ModelBudgetDay.budget_day).where(ModelBudgetDay.budget_day == day).with_for_update()
    )
    row = db.scalar(
        select(ModelBudgetReservation)
        .where(ModelBudgetReservation.id == reservation_id)
        .with_for_update()
    )
    if row is None:
        raise ModelBudgetUnavailable("model budget reservation does not exist")
    if row.state not in {"held", "unreconciled"}:
        raise ModelBudgetBlocked("只有held/unreconciled预留可以人工核对")
    if action == "release":
        if row.actual_usd is not None or row.actual_cny is not None:
            raise ModelBudgetBlocked("已有已观察到费用的预留只能按实际金额结算")
        row.state = "released"
        row.released_at = now_utc
    elif action == "settle":
        if actual_usd is None:
            raise ModelBudgetBlocked("settle 必须给出经核实的 actual_usd")
        actual_usd = _ceil_money(Decimal(actual_usd))
        if actual_usd < 0:
            raise ModelBudgetBlocked("actual_usd 必须非负")
        row.actual_usd = actual_usd
        row.actual_cny = _ceil_money(actual_usd * Decimal(row.fx_rate_cny_per_usd))
        row.state = "settled"
        row.settled_at = now_utc
    else:
        raise ModelBudgetBlocked("action 必须是 settle 或 release")
    row.resolved_by_user_id = actor.id
    row.resolution_note = reason[:2000]
    row.evidence_ref = evidence_ref[:500]
    db.flush()
    return row


def add_budget_adjustment(
    db: Session,
    *,
    settings: Settings,
    actor: User,
    budget_day: date,
    amount_usd: Decimal,
    reason: str,
    evidence_ref: str,
    reservation_id: UUID | None = None,
    now: datetime | None = None,
) -> ModelBudgetAdjustment:
    """Founder-only positive adjustment for final invoice amount over local usage."""

    if actor.role != "founder":
        raise ModelBudgetBlocked("仅创始人可以添加模型预算调整")
    amount_usd = _ceil_money(Decimal(amount_usd))
    if amount_usd <= 0:
        raise ModelBudgetBlocked("预算调整必须为正数")
    now_utc = _validate_now(now or datetime.now(UTC))
    db.execute(
        pg_insert(ModelBudgetDay)
        .values(
            budget_day=budget_day,
            limit_cny=LEGAL_DAILY_CAP_CNY,
            created_at=now_utc,
        )
        .on_conflict_do_nothing(index_elements=[ModelBudgetDay.budget_day])
    )
    day_row = db.scalar(
        select(ModelBudgetDay).where(ModelBudgetDay.budget_day == budget_day).with_for_update()
    )
    if day_row is None:
        raise ModelBudgetUnavailable("model budget day does not exist")
    rate = _guard_fx_rate(settings)
    adjustment = ModelBudgetAdjustment(
        budget_day=budget_day,
        reservation_id=reservation_id,
        kind="invoice_extra",
        amount_usd=amount_usd,
        amount_cny=_ceil_money(amount_usd * rate),
        fx_rate_cny_per_usd=rate,
        evidence_ref=evidence_ref,
        reason=reason,
        created_by_user_id=actor.id,
        created_at=now_utc,
    )
    db.add(adjustment)
    db.flush()
    return adjustment
