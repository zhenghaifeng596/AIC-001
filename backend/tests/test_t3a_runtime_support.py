from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_company.config import Settings
from ai_company.logging_json import JsonFormatter


def _settings(**overrides: str) -> Settings:
    values = {
        "app_env": "staging",
        "database_url": "postgresql+psycopg://t3a_app:test-only@db:5432/t3a",
        "jwt_secret": "t" * 48,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_staging_environment_is_explicitly_supported() -> None:
    settings = _settings()
    assert settings.app_env == "staging"


def test_unknown_environment_is_still_rejected() -> None:
    with pytest.raises(ValidationError):
        _settings(app_env="not-an-environment")


def test_staging_does_not_enable_model_or_t2_runtime() -> None:
    settings = _settings()
    assert settings.model_live_calls_enabled is False
    assert settings.t2_runtime_enabled is False
    assert settings.t2_tool_loop_enabled is False
    assert settings.t2_sandbox_enabled is False


def test_json_formatter_emits_one_parseable_structured_record() -> None:
    record = logging.LogRecord(
        name="ai_company.test",
        level=logging.INFO,
        pathname=Path(__file__).as_posix(),
        lineno=1,
        msg="health probe %s",
        args=("ok",),
        exc_info=None,
    )
    line = JsonFormatter().format(record)
    payload = json.loads(line)
    assert payload["level"] == "INFO"
    assert payload["logger"] == "ai_company.test"
    assert payload["message"] == "health probe ok"
    assert payload["timestamp"].endswith("Z")
    assert "\n" not in line


def test_json_formatter_includes_exception_without_breaking_json() -> None:
    try:
        raise RuntimeError("synthetic failure")
    except RuntimeError:
        import sys

        exc_info = sys.exc_info()
    record = logging.LogRecord(
        name="ai_company.test",
        level=logging.ERROR,
        pathname=Path(__file__).as_posix(),
        lineno=1,
        msg="synthetic failure",
        args=(),
        exc_info=exc_info,
    )
    payload = json.loads(JsonFormatter().format(record))
    assert "synthetic failure" in payload["exception"]
    assert payload["exception"].startswith("Traceback")
