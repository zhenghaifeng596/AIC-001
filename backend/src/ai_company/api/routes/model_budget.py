"""Founder-only A4 daily model budget reporting/reconciliation endpoints."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from ai_company.api.deps import FounderUser, SessionDep, SettingsDep
from ai_company.schemas.model_budget import (
    BudgetAdjustmentCreateRequest,
    BudgetAdjustmentRead,
    BudgetReconcileRequest,
    BudgetReservationRead,
    ModelBudgetDayRead,
)
from ai_company.services.model_budget import (
    ModelBudgetBlocked,
    ModelBudgetUnavailable,
    add_budget_adjustment,
    day_budget_report,
    reconcile_reservation,
)

router = APIRouter(prefix="/model-budget", tags=["model-budget"])


@router.get("/days/{budget_day}", response_model=ModelBudgetDayRead)
def get_budget_day(
    budget_day: date,
    db: SessionDep,
    current_user: FounderUser,
    settings: SettingsDep,
) -> dict[str, object]:
    del current_user
    return day_budget_report(db, budget_day=budget_day, settings=settings)


@router.post(
    "/reservations/{reservation_id}/reconcile",
    response_model=BudgetReservationRead,
)
def reconcile_budget_reservation(
    reservation_id: UUID,
    payload: BudgetReconcileRequest,
    db: SessionDep,
    current_user: FounderUser,
) -> BudgetReservationRead:
    try:
        row = reconcile_reservation(
            db,
            reservation_id=reservation_id,
            actor=current_user,
            action=payload.action,
            actual_usd=payload.actual_usd,
            reason=payload.reason,
            evidence_ref=payload.evidence_ref,
        )
        db.commit()
        db.refresh(row)
        return row
    except ModelBudgetBlocked as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ModelBudgetUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="对账证据或数据重复") from exc


@router.post(
    "/adjustments",
    response_model=BudgetAdjustmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_budget_adjustment(
    payload: BudgetAdjustmentCreateRequest,
    db: SessionDep,
    current_user: FounderUser,
    settings: SettingsDep,
) -> BudgetAdjustmentRead:
    try:
        adjustment = add_budget_adjustment(
            db,
            settings=settings,
            actor=current_user,
            budget_day=payload.budget_day,
            amount_usd=payload.amount_usd,
            reason=payload.reason,
            evidence_ref=payload.evidence_ref,
            reservation_id=payload.reservation_id,
        )
        db.commit()
        db.refresh(adjustment)
        return adjustment
    except ModelBudgetBlocked as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ModelBudgetUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="调整证据已记账，不能重复") from exc
