from __future__ import annotations

import io
import json
import urllib.error
from decimal import Decimal

import pytest
from pydantic import SecretStr

from ai_company.config import Settings
from ai_company.llm import deepseek as deepseek_module
from ai_company.llm.base import (
    ModelCallsDisabledError,
    ModelMessage,
    ModelProviderError,
    ModelRequest,
)
from ai_company.llm.deepseek import DeepSeekProvider
from ai_company.llm.pricing import (
    calculate_cost_breakdown_usd,
    calculate_cost_usd,
    estimate_request_max_cost_usd,
)


def _settings(*, live: bool = True) -> Settings:
    return Settings(
        app_env="test",
        database_url="postgresql+psycopg://postgres@127.0.0.1:55432/ai_company_test",
        jwt_secret="llm-test-jwt-secret-" + "q" * 40,
        deepseek_api_key=SecretStr("test-only-provider-key") if live else None,
        deepseek_model="deepseek-flash",
        model_live_calls_enabled=live,
        model_task_budget_usd=Decimal("0.10") if live else Decimal("0"),
        manager_max_output_tokens=1200,
        manager_max_input_chars=12_000,
        manager_timeout_seconds=15,
    )


def _request() -> ModelRequest:
    return ModelRequest(
        model="deepseek-flash",
        messages=(
            ModelMessage(role="system", content="return a json object"),
            ModelMessage(role="user", content="say hello"),
        ),
        max_output_tokens=1200,
    )


def _payload(content: str | None = '{"ok":true}', finish_reason: str = "stop") -> dict:
    return {
        "id": "chatcmpl-unit-test",
        "model": "deepseek-flash",
        "choices": [
            {
                "finish_reason": finish_reason,
                "message": {"content": content},
            }
        ],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "prompt_cache_hit_tokens": 5,
            "prompt_cache_miss_tokens": 95,
        },
    }


class FakeHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._data = json.dumps(payload).encode()

    def __enter__(self) -> FakeHTTPResponse:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, limit: int) -> bytes:
        return self._data[:limit]


def _respond_with(payload: dict) -> object:
    def respond(*_: object, **__: object) -> FakeHTTPResponse:
        return FakeHTTPResponse(payload)

    return respond


def test_price_breakdown_matches_official_flash_peak_rates() -> None:
    breakdown = calculate_cost_breakdown_usd(
        "deepseek-flash",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
        cache_hit_tokens=0,
    )

    assert breakdown.input_cost_usd == Decimal("0.300000")
    assert breakdown.output_cost_usd == Decimal("1.200000")
    assert breakdown.total_cost_usd == Decimal("1.500000")


def test_cache_hit_tokens_use_the_cheaper_input_price() -> None:
    breakdown = calculate_cost_breakdown_usd(
        "deepseek-flash",
        prompt_tokens=1_000_000,
        completion_tokens=0,
        cache_hit_tokens=1_000_000,
    )
    assert breakdown.total_cost_usd == Decimal("0.006000")


def test_pricing_rejects_unknown_model_and_invalid_usage() -> None:
    with pytest.raises(ValueError):
        calculate_cost_usd("unknown-model", prompt_tokens=1, completion_tokens=1)
    with pytest.raises(ValueError):
        calculate_cost_usd("deepseek-flash", prompt_tokens=-1, completion_tokens=0)
    with pytest.raises(ValueError):
        calculate_cost_usd(
            "deepseek-flash", prompt_tokens=1, completion_tokens=0, cache_hit_tokens=2
        )


def test_cost_upper_bound_covers_protocol_and_output_tokens() -> None:
    estimate = estimate_request_max_cost_usd("deepseek-flash", ["a" * 100], max_output_tokens=1200)
    assert estimate == calculate_cost_usd(
        "deepseek-flash", prompt_tokens=1124, completion_tokens=1200
    )
    assert estimate > Decimal("0")


def test_provider_refuses_live_call_when_flag_is_disabled() -> None:
    provider = DeepSeekProvider(_settings(live=False))
    with pytest.raises(ModelCallsDisabledError):
        provider.generate(_request())


def test_provider_sends_json_request_and_parses_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: int) -> FakeHTTPResponse:
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeHTTPResponse(_payload())

    monkeypatch.setattr(deepseek_module.urllib.request, "urlopen", fake_urlopen)
    result = DeepSeekProvider(_settings()).generate(_request())
    sent = captured["request"]
    assert isinstance(sent, urllib.request.Request)
    body = json.loads(sent.data or b"{}")

    assert body["model"] == "deepseek-flash"
    assert body["response_format"] == {"type": "json_object"}
    assert body["thinking"] == {"type": "disabled"}
    assert body["max_tokens"] == 1200
    assert body["stream"] is False
    assert sent.get_header("Authorization").startswith("Bearer ")
    assert captured["timeout"] == 15
    assert result.content == '{"ok":true}'
    assert result.request_id == "chatcmpl-unit-test"
    assert result.usage.prompt_tokens == 100
    assert result.usage.cached_input_tokens == 5
    assert result.latency_ms >= 0


def test_provider_http_error_is_sanitized(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_with_401(*_: object, **__: object) -> None:
        raise urllib.error.HTTPError(
            "https://api.deepseek.com/chat/completions",
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"error":{"code":"authentication_error"}}'),
        )

    monkeypatch.setattr(deepseek_module.urllib.request, "urlopen", fail_with_401)
    with pytest.raises(ModelProviderError) as caught:
        DeepSeekProvider(_settings()).generate(_request())
    assert caught.value.status_code == 401
    assert caught.value.error_code == "authentication_error"
    assert caught.value.retryable is False
    assert "test-only-provider-key" not in str(caught.value)


def test_provider_rejects_truncated_or_empty_output(monkeypatch: pytest.MonkeyPatch) -> None:
    for payload in (_payload(finish_reason="length"), _payload(content="   ")):
        monkeypatch.setattr(
            deepseek_module.urllib.request,
            "urlopen",
            _respond_with(payload),
        )
        with pytest.raises(ModelProviderError):
            DeepSeekProvider(_settings()).generate(_request())
