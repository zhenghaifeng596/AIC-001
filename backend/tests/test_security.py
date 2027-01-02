from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from ai_company.config import Settings
from ai_company.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "test",
        "database_url": "postgresql+psycopg://postgres@127.0.0.1:55432/ai_company_test",
        "jwt_secret": "unit-test-jwt-secret-" + "x" * 40,
        "model_live_calls_enabled": False,
        "model_task_budget_usd": Decimal("0"),
    }
    values.update(overrides)
    return Settings(**values)


def test_password_hash_never_stores_plaintext() -> None:
    password_hash = hash_password("UnitTestPassword123")

    assert password_hash != "UnitTestPassword123"
    assert password_hash.startswith("$argon2")
    assert verify_password("UnitTestPassword123", password_hash) is True
    assert verify_password("wrong-password", password_hash) is False


def test_invalid_password_hash_is_rejected() -> None:
    assert verify_password("anything", "not-a-valid-argon2-hash") is False


def test_access_token_round_trip() -> None:
    settings = make_settings()
    user_id = uuid4()
    token = create_access_token(user_id, "founder", settings)

    assert token != settings.jwt_secret
    assert decode_access_token(token, settings) == user_id


def test_tampered_expired_or_wrongly_signed_token_is_rejected() -> None:
    settings = make_settings()
    user_id = uuid4()
    valid = create_access_token(user_id, "member", settings)
    wrong_secret = make_settings(jwt_secret="wrong-jwt-secret-" + "y" * 40)
    expired = create_access_token(
        user_id,
        "member",
        settings,
        now=datetime.now(UTC) - timedelta(minutes=5),
        expires_delta=timedelta(seconds=-1),
    )

    assert decode_access_token(valid[:-1] + ("a" if valid[-1] != "a" else "b"), settings) is None
    assert decode_access_token(valid, wrong_secret) is None
    assert decode_access_token(expired, settings) is None
    assert decode_access_token("not-a-jwt", settings) is None


def test_settings_reject_non_postgres_database_and_short_secret() -> None:
    with pytest.raises(ValidationError):
        make_settings(database_url="sqlite:///local.db")
    with pytest.raises(ValidationError):
        make_settings(jwt_secret="too-short")
    with pytest.raises(ValidationError):
        make_settings(jwt_secret="replace_with_a_placeholder_value_that_is_long_enough")
