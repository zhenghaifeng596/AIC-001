from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BudgetUnresolvedRead(BaseModel):
    id: UUID
    task_id: UUID | None
    call_site: str
    state: str
    reserved_cny: Decimal
    actual_cny: Decimal | None
    created_at: str | None


class ModelBudgetDayRead(BaseModel):
    budget_day: date
    limit_cny: Decimal
    used_cny: Decimal
    available_cny: Decimal
    held_cny: Decimal
    settled_cny: Decimal
    unreconciled_cny: Decimal
    adjustments_cny: Decimal
    unresolved_count: int
    blocked: bool
    unresolved: list[BudgetUnresolvedRead]


class BudgetReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["settle", "release"]
    actual_usd: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=6)
    reason: str = Field(min_length=1, max_length=2000)
    evidence_ref: str = Field(min_length=1, max_length=500)


class BudgetReservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    budget_day: date
    task_id: UUID | None
    call_site: str
    state: str
    reserved_usd: Decimal
    reserved_cny: Decimal
    fx_rate_cny_per_usd: Decimal
    actual_usd: Decimal | None
    actual_cny: Decimal | None
    model_usage_id: UUID | None
    resolved_by_user_id: UUID | None
    resolution_note: str | None
    evidence_ref: str | None
    settled_at: datetime | None
    unreconciled_at: datetime | None
    released_at: datetime | None


class BudgetAdjustmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    budget_day: date
    reservation_id: UUID | None = None
    amount_usd: Decimal = Field(gt=0, max_digits=14, decimal_places=6)
    reason: str = Field(min_length=1, max_length=2000)
    evidence_ref: str = Field(min_length=1, max_length=500)


class BudgetAdjustmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    budget_day: date
    reservation_id: UUID | None
    kind: str
    amount_usd: Decimal
    amount_cny: Decimal
    fx_rate_cny_per_usd: Decimal
    evidence_ref: str
    reason: str
    created_by_user_id: UUID
