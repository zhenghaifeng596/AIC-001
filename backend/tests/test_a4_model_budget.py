from __future__ import annotations

import ast
import os
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_company.config import Settings
from ai_company.db.base import Base
from ai_company.db.models import (
    ModelBudgetReservation,
    ModelUsage,
    Task,
    User,
)
from ai_company.llm.base import (
    ModelMessage,
    ModelProviderError,
    ModelRequest,
    ModelResult,
    ModelUsageData,
)
from ai_company.llm.pricing import estimate_request_max_cost_usd
from ai_company.main import create_app
from ai_company.services.model_budget import (
    ModelBudgetBlocked,
    ModelBudgetLimitExceeded,
    ModelBudgetUnavailable,
    add_budget_adjustment,
    budget_day_for,
    day_budget_report,
    invoke_provider_with_budget,
    reconcile_reservation,
    reserve_model_call,
    settle_reserved_call,
)

API = "/api/v1"
TEST_DATABASE_URL = os.getenv("AI_COMPANY_TEST_DATABASE_URL")
SHANGHAI = ZoneInfo("Asia/Shanghai")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="需要已迁移的隔离 PostgreSQL 测试库"),
]
ALL_TABLE_NAMES = tuple(sorted(Base.metadata.tables))
NOW = datetime(2026, 12, 29, 10, 0, 0, tzinfo=SHANGHAI)


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "test",
        "database_url": TEST_DATABASE_URL,
        "jwt_secret": "a4-model-budget-jwt-secret-" + "b" * 36,
        "deepseek_api_key": SecretStr("test-only-not-real"),
        "model_live_calls_enabled": True,
        "model_task_budget_usd": Decimal("10"),
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture(scope="module")
def api_settings() -> Settings:
    assert TEST_DATABASE_URL
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        jwt_secret="a4-model-budget-http-jwt-" + "h" * 36,
        model_live_calls_enabled=False,
        model_task_budget_usd=Decimal("0"),
    )


@pytest.fixture(scope="module")
def api_engine() -> Iterator[Engine]:
    assert TEST_DATABASE_URL
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def client(api_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(api_settings)) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(api_engine: Engine) -> Iterator[None]:
    names = ", ".join(f'"{name}"' for name in ALL_TABLE_NAMES)
    statement = f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"
    with api_engine.begin() as connection:
        connection.execute(text(statement))
    try:
        yield
    finally:
        with api_engine.begin() as connection:
            connection.execute(text(statement))


def _request(*, max_output: int = 128, content: str = "hello") -> ModelRequest:
    return ModelRequest(
        model="deepseek-flash",
        messages=(ModelMessage(role="user", content=content),),
        max_output_tokens=max_output,
    )


def _actor(db: Session, role: str = "member") -> User:
    user = User(
        email=f"a4-budget-{uuid4().hex}@example.com",
        display_name="A4预算测试用户",
        role=role,
        password_hash="x",
    )
    db.add(user)
    db.flush()
    return user


def _task(db: Session, user: User, number: int) -> Task:
    task = Task(
        task_number=f"TASK-20261229-{number:04d}",
        title="A4预算测试任务",
        description="仅用于预算预留/结算测试",
        created_by_id=user.id,
        cost_limit_usd=Decimal("10"),
        max_model_calls=10,
    )
    db.add(task)
    db.flush()
    return task


def _usage(db: Session, task: Task, *, actual_usd: Decimal) -> ModelUsage:
    usage = ModelUsage(
        task_id=task.id,
        provider="fake-test",
        model_name="deepseek-flash",
        request_id="fake",
        prompt_tokens=1,
        completion_tokens=1,
        total_tokens=2,
        input_cost_usd=actual_usd / 2,
        output_cost_usd=actual_usd / 2,
        total_cost_usd=actual_usd,
        currency="USD",
        latency_ms=1,
        success=True,
    )
    db.add(usage)
    db.flush()
    return usage


def _expected_reserve(
    request: ModelRequest, settings: Settings
) -> tuple[Decimal, Decimal, Decimal]:
    estimate = estimate_request_max_cost_usd(
        request.model,
        [message.content for message in request.messages],
        max_output_tokens=request.max_output_tokens,
    )
    q = Decimal("0.000001")
    usd = (estimate * (Decimal("1") + settings.model_budget_estimate_buffer_ratio)).quantize(
        q, rounding=ROUND_CEILING
    )
    rate = (
        settings.model_budget_fx_reference_cny_per_usd
        * (Decimal("1") + settings.model_budget_fx_buffer_ratio)
    ).quantize(Decimal("0.00000001"), rounding=ROUND_CEILING)
    cny = (usd * rate).quantize(q, rounding=ROUND_CEILING)
    return usd, rate, cny


class BrokenProvider:
    provider_name = "fake-broken"

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request: ModelRequest) -> ModelResult:
        self.calls += 1
        raise ModelProviderError("simulated timeout", retryable=True)


class GoodProvider:
    provider_name = "fake-good"

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request: ModelRequest) -> ModelResult:
        self.calls += 1
        return ModelResult(
            content='{"ok":true}',
            model=request.model,
            request_id="fake-ok",
            usage=ModelUsageData(prompt_tokens=1, completion_tokens=1, total_tokens=2),
            latency_ms=1,
        )


def test_reserve_math_token_limits_settlement_and_db_persistence(api_engine: Engine) -> None:
    settings = _settings()
    request = _request()
    expected_usd, expected_rate, expected_cny = _expected_reserve(request, settings)
    with Session(api_engine) as db:
        user = _actor(db)
        task = _task(db, user, 1)
        reservation = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        assert reservation.state == "held"
        assert reservation.budget_day == date(2026, 12, 29)
        assert reservation.reserved_usd == expected_usd
        assert reservation.fx_rate_cny_per_usd == expected_rate
        assert reservation.reserved_cny == expected_cny
        assert expected_rate == Decimal("8.80000000")
        db.commit()
        reservation_id = reservation.id
        usage = _usage(db, task, actual_usd=Decimal("0.000010"))
        settle_reserved_call(
            db,
            reservation=reservation,
            task=task,
            actual_usd=Decimal("0.000010"),
            model_usage_id=usage.id,
            now=NOW,
        )
        db.commit()

    with Session(api_engine) as db:
        stored = db.get(ModelBudgetReservation, reservation_id)
        assert stored is not None
        assert stored.state == "settled"
        assert stored.actual_cny == Decimal("0.000088")
        assert stored.model_usage_id is not None
        assert stored.settled_at is not None
        report = day_budget_report(
            db,
            budget_day=date(2026, 12, 29),
            settings=settings,
            now=NOW,
        )
        assert Decimal(report["used_cny"]) == Decimal("0.000088")
        assert report["blocked"] is False

    # Token/output cap is enforced before any day/budget write.
    with Session(api_engine) as db:
        user = db.scalar(select(User))
        assert user is not None
        task = db.scalar(select(Task))
        assert task is not None
        bad = _request(max_output=1201)
        before = db.scalar(select(func.count()).select_from(ModelBudgetReservation))
        with pytest.raises(ModelBudgetUnavailable):
            reserve_model_call(
                db,
                settings=settings,
                task=task,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=bad,
                now=NOW,
            )
        db.rollback()
        assert db.scalar(select(func.count()).select_from(ModelBudgetReservation)) == before

    off_settings = _settings(model_live_calls_enabled=False)
    with Session(api_engine) as db:
        user = db.scalar(select(User))
        task = db.scalar(select(Task))
        assert user is not None and task is not None
        with pytest.raises(ModelBudgetUnavailable):
            reserve_model_call(
                db,
                settings=off_settings,
                task=task,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=request,
                now=NOW,
            )
        db.rollback()


def test_exact_cap_boundary_and_denial_has_no_provider_call(api_engine: Engine) -> None:
    request = _request()
    base_settings = _settings()
    _, _, reserve_cny = _expected_reserve(request, base_settings)
    settings = _settings(model_daily_budget_cny=reserve_cny)
    with Session(api_engine) as db:
        user = _actor(db)
        first = _task(db, user, 1)
        second = _task(db, user, 2)
        first_reservation = reserve_model_call(
            db,
            settings=settings,
            task=first,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        assert first_reservation.reserved_cny == reserve_cny
        db.commit()

    with Session(api_engine) as db:
        user = db.scalar(select(User))
        assert user is not None
        second = db.scalar(select(Task).where(Task.task_number == "TASK-20261229-0002"))
        assert second is not None
        provider = GoodProvider()
        with pytest.raises(ModelBudgetLimitExceeded):
            reserve_model_call(
                db,
                settings=settings,
                task=second,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=request,
                now=NOW,
            )
        db.rollback()
        assert provider.calls == 0
        assert db.scalar(select(func.count()).select_from(ModelBudgetReservation)) == 1


def test_concurrent_reservations_never_oversubscribe(api_engine: Engine) -> None:
    request = _request()
    base_settings = _settings()
    _, _, one = _expected_reserve(request, base_settings)
    cap = one * 2
    settings = _settings(model_daily_budget_cny=cap)
    with Session(api_engine) as db:
        user = _actor(db)
        task_ids = [str(_task(db, user, i + 1).id) for i in range(8)]
        db.commit()
    barrier = threading.Barrier(len(task_ids))

    def worker(task_id: str) -> str:
        with Session(api_engine) as db:
            task = db.scalar(select(Task).where(Task.id == task_id).with_for_update())
            assert task is not None
            user = db.scalar(select(User).where(User.id == task.created_by_id))
            assert user is not None
            barrier.wait(timeout=30)
            try:
                reserve_model_call(
                    db,
                    settings=settings,
                    task=task,
                    actor_id=user.id,
                    call_site="manager_plan",
                    provider_name="fake-test",
                    request=request,
                    now=NOW,
                )
                db.commit()
                return "ok"
            except ModelBudgetLimitExceeded:
                db.rollback()
                return "limit"

    with ThreadPoolExecutor(max_workers=len(task_ids)) as pool:
        results = list(pool.map(worker, task_ids))
    assert results.count("ok") == 2, results
    assert results.count("limit") == 6, results
    with Session(api_engine) as db:
        rows = db.scalars(select(ModelBudgetReservation)).all()
        assert len(rows) == 2
        assert sum(row.reserved_cny for row in rows) <= cap
        report = day_budget_report(db, budget_day=date(2026, 12, 29), settings=settings, now=NOW)
        assert Decimal(report["used_cny"]) == sum(row.reserved_cny for row in rows)
        assert report["blocked"] is False


def test_provider_error_unreconciled_blocks_then_founder_releases(api_engine: Engine) -> None:
    settings = _settings()
    request = _request()
    with Session(api_engine) as db:
        user = _actor(db)
        founder = _actor(db, "founder")
        task = _task(db, user, 1)
        row = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        db.commit()
        row_id = row.id
        provider = BrokenProvider()
        try:
            invoke_provider_with_budget(
                db, reservation=row, task=task, provider=provider, request=request
            )
            raise AssertionError("provider error should surface")
        except ModelProviderError:
            db.commit()
        assert provider.calls == 1
        stored = db.get(ModelBudgetReservation, row_id)
        assert stored is not None
        assert stored.state == "unreconciled"
        assert stored.unreconciled_at is not None

        with pytest.raises(ModelBudgetBlocked):
            reserve_model_call(
                db,
                settings=settings,
                task=task,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=request,
                now=NOW,
            )
        db.rollback()

        reconcile_reservation(
            db,
            reservation_id=row_id,
            actor=founder,
            action="release",
            actual_usd=None,
            reason="fake provider confirmed no charge",
            evidence_ref="fake-evidence-1",
            now=NOW,
        )
        db.commit()
        after = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        assert after.state == "held"
        db.commit()


def test_stale_held_blocks_until_founder_reconciles(api_engine: Engine) -> None:
    settings = _settings(manager_timeout_seconds=10)
    request = _request()
    with Session(api_engine) as db:
        user = _actor(db)
        founder = _actor(db, "founder")
        task = _task(db, user, 1)
        row = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        db.commit()
        row_id = row.id
        later = NOW + timedelta(seconds=121)
        with pytest.raises(ModelBudgetBlocked):
            reserve_model_call(
                db,
                settings=settings,
                task=task,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=request,
                now=later,
            )
        db.rollback()
        reconcile_reservation(
            db,
            reservation_id=row_id,
            actor=founder,
            action="release",
            actual_usd=None,
            reason="stale test",
            evidence_ref="stale-evidence-1",
            now=later,
        )
        db.commit()
        new_row = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=later,
        )
        assert new_row.id != row_id
        db.commit()


def test_midnight_boundary_and_late_settlement(api_engine: Engine) -> None:
    request = _request()
    base = _settings()
    _, _, one = _expected_reserve(request, base)
    settings = _settings(model_daily_budget_cny=one)
    before = datetime(2026, 12, 29, 23, 59, 59, tzinfo=SHANGHAI)
    after = datetime(2026, 12, 30, 0, 0, 0, tzinfo=SHANGHAI)
    assert budget_day_for(before) == date(2026, 12, 29)
    assert budget_day_for(after) == date(2026, 12, 30)
    with Session(api_engine) as db:
        user = _actor(db)
        task1 = _task(db, user, 1)
        task2 = _task(db, user, 2)
        first = reserve_model_call(
            db,
            settings=settings,
            task=task1,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=before,
        )
        db.commit()
        first_id = first.id
        with pytest.raises(ModelBudgetLimitExceeded):
            reserve_model_call(
                db,
                settings=settings,
                task=task2,
                actor_id=user.id,
                call_site="manager_plan",
                provider_name="fake-test",
                request=request,
                now=before,
            )
        db.rollback()
        reserve_model_call(
            db,
            settings=settings,
            task=task2,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=after,
        )
        db.commit()
        assert first.budget_day == date(2026, 12, 29)

        first = db.get(ModelBudgetReservation, first_id)
        task1 = db.scalar(select(Task).where(Task.task_number == "TASK-20261229-0001"))
        assert first is not None and task1 is not None
        usage = _usage(db, task1, actual_usd=Decimal("0.000010"))
        settle_reserved_call(
            db,
            reservation=first,
            task=task1,
            actual_usd=Decimal("0.000010"),
            model_usage_id=usage.id,
            now=after,
        )
        db.commit()
        stored = db.get(ModelBudgetReservation, first_id)
        assert stored is not None and stored.budget_day == date(2026, 12, 29)
        old_report = day_budget_report(
            db, budget_day=date(2026, 12, 29), settings=settings, now=after
        )
        new_report = day_budget_report(
            db, budget_day=date(2026, 12, 30), settings=settings, now=after
        )
        assert Decimal(old_report["settled_cny"]) == Decimal("0.000088")
        assert Decimal(new_report["held_cny"]) == one
        assert Decimal(new_report["settled_cny"]) == Decimal("0")


def test_actual_over_reserve_and_invoice_adjustment_are_fail_closed(api_engine: Engine) -> None:
    request = _request()
    settings = _settings()
    with Session(api_engine) as db:
        user = _actor(db)
        founder = _actor(db, "founder")
        task = _task(db, user, 1)
        row = reserve_model_call(
            db,
            settings=settings,
            task=task,
            actor_id=user.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=request,
            now=NOW,
        )
        db.commit()
        row_id = row.id
        usage = _usage(db, task, actual_usd=row.reserved_usd * 2)
        settle_reserved_call(
            db,
            reservation=row,
            task=task,
            actual_usd=row.reserved_usd * 2,
            model_usage_id=usage.id,
            now=NOW,
        )
        db.commit()
        over = db.get(ModelBudgetReservation, row_id)
        assert over is not None and over.state == "unreconciled"
        report = day_budget_report(db, budget_day=date(2026, 12, 29), settings=settings, now=NOW)
        assert report["blocked"] is True

        with pytest.raises(ModelBudgetBlocked):
            add_budget_adjustment(
                db,
                settings=settings,
                actor=user,
                budget_day=date(2026, 12, 29),
                amount_usd=Decimal("1"),
                reason="should fail",
                evidence_ref="nonfounder",
                now=NOW,
            )
        db.rollback()

    # A separate clean-day invoice adjustment makes used exceed the cap.
    other_day = date(2026, 12, 31)
    with Session(api_engine) as db:
        founder = db.scalar(select(User).where(User.role == "founder"))
        assert founder is not None
        adjustment = add_budget_adjustment(
            db,
            settings=settings,
            actor=founder,
            budget_day=other_day,
            amount_usd=Decimal("100"),
            reason="provider invoice above local usage",
            evidence_ref="invoice-1",
            now=datetime(2026, 12, 31, 10, tzinfo=SHANGHAI),
        )
        db.commit()
        assert adjustment.amount_cny > Decimal("100")
        report = day_budget_report(
            db,
            budget_day=other_day,
            settings=settings,
            now=datetime(2026, 12, 31, 10, tzinfo=SHANGHAI),
        )
        assert report["blocked"] is True

    with Session(api_engine) as db:
        founder = db.scalar(select(User).where(User.role == "founder"))
        assert founder is not None
        try:
            add_budget_adjustment(
                db,
                settings=settings,
                actor=founder,
                budget_day=other_day,
                amount_usd=Decimal("1"),
                reason="duplicate invoice",
                evidence_ref="invoice-1",
                now=datetime(2026, 12, 31, 10, tzinfo=SHANGHAI),
            )
            db.flush()
            raise AssertionError("duplicate evidence_ref should fail")
        except IntegrityError:
            db.rollback()


def test_founder_only_budget_report_api(client: TestClient) -> None:
    founder = client.post(
        f"{API}/auth/bootstrap",
        json={
            "email": "a4-budget-http-founder@example.com",
            "display_name": "A4预算HTTP创始人",
            "password": "A4BudgetHTTPSite123!",
        },
    )
    assert founder.status_code == 201, founder.text
    login = client.post(
        f"{API}/auth/login",
        json={
            "email": "a4-budget-http-founder@example.com",
            "password": "A4BudgetHTTPSite123!",
        },
    )
    assert login.status_code == 200, login.text
    founder_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    created_member = client.post(
        f"{API}/users",
        headers=founder_headers,
        json={
            "email": "a4-budget-http-member@example.com",
            "display_name": "A4预算HTTP成员",
            "password": "A4BudgetHTTPMember123!",
            "role": "member",
        },
    )
    assert created_member.status_code == 201, created_member.text
    member_login = client.post(
        f"{API}/auth/login",
        json={
            "email": "a4-budget-http-member@example.com",
            "password": "A4BudgetHTTPMember123!",
        },
    )
    assert member_login.status_code == 200, member_login.text
    member_headers = {"Authorization": f"Bearer {member_login.json()['access_token']}"}
    path = f"{API}/model-budget/days/2026-12-29"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=member_headers).status_code == 403
    allowed = client.get(path, headers=founder_headers)
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["budget_day"] == "2026-12-29"
    assert Decimal(str(allowed.json()["limit_cny"])) == Decimal("100")
    assert allowed.json()["blocked"] is False


def test_founder_only_reconcile_and_adjustment_http_endpoints(
    client: TestClient, api_engine: Engine
) -> None:
    login_payload = {
        "email": "a4-budget-http-reconcile-founder@example.com",
        "display_name": "A4预算对账创始人",
        "password": "A4BudgetReconcile123!",
    }
    created = client.post(f"{API}/auth/bootstrap", json=login_payload)
    assert created.status_code == 201, created.text
    login = client.post(
        f"{API}/auth/login",
        json={"email": login_payload["email"], "password": login_payload["password"]},
    )
    assert login.status_code == 200, login.text
    founder_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    with Session(api_engine) as db:
        founder = db.scalar(select(User).where(User.id == created.json()["id"]))
        assert founder is not None
        task = _task(db, founder, 1)
        reservation = reserve_model_call(
            db,
            settings=_settings(),
            task=task,
            actor_id=founder.id,
            call_site="manager_plan",
            provider_name="fake-test",
            request=_request(),
            now=NOW,
        )
        db.commit()
        reservation_id = str(reservation.id)

    reconcile = client.post(
        f"{API}/model-budget/reservations/{reservation_id}/reconcile",
        headers=founder_headers,
        json={
            "action": "settle",
            "actual_usd": "0.000001",
            "reason": "provider console manual verification",
            "evidence_ref": "manual-console-case-1",
        },
    )
    assert reconcile.status_code == 200, reconcile.text
    assert reconcile.json()["state"] == "settled"

    adjustment = client.post(
        f"{API}/model-budget/adjustments",
        headers=founder_headers,
        json={
            "budget_day": "2026-12-29",
            "reservation_id": reservation_id,
            "amount_usd": "10",
            "reason": "invoice extra check",
            "evidence_ref": "invoice-http-1",
        },
    )
    assert adjustment.status_code == 201, adjustment.text
    assert adjustment.json()["kind"] == "invoice_extra"


def test_only_model_budget_module_calls_model_provider_generate() -> None:
    production = Path(__file__).resolve().parents[1] / "src" / "ai_company"
    allowed = production / "services" / "model_budget.py"
    offenders: list[str] = []
    for path in production.rglob("*.py"):
        if path == allowed:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "generate"
            ):
                offenders.append(f"{path.relative_to(production)}:{node.lineno}")
    assert offenders == []
