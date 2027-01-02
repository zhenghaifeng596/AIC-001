from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Any

from ai_company.config import Settings
from ai_company.llm.base import (
    ModelCallsDisabledError,
    ModelProviderError,
    ModelRequest,
    ModelResult,
    ModelUsageData,
)


class DeepSeekProvider:
    provider_name = "deepseek"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def generate(self, request: ModelRequest) -> ModelResult:
        settings = self._settings
        if not settings.model_live_calls_enabled:
            raise ModelCallsDisabledError("真实模型调用尚未获得用户同意或未启用")
        if settings.deepseek_api_key is None:
            raise ModelProviderError("DeepSeek API Key 未配置")
        if request.model != settings.deepseek_model:
            raise ModelProviderError("请求模型与已启用的 DeepSeek 模型不一致")

        body: dict[str, Any] = {
            "model": request.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in request.messages
            ],
            "max_tokens": request.max_output_tokens,
            "temperature": request.temperature,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        if request.json_mode:
            body["response_format"] = {"type": "json_object"}

        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        http_request = urllib.request.Request(
            f"{settings.deepseek_base_url}/chat/completions",
            data=encoded,
            method="POST",
            headers={
                "Authorization": f"Bearer {settings.deepseek_api_key.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "ai-company/0.1",
            },
        )
        started = time.monotonic()
        try:
            with urllib.request.urlopen(
                http_request, timeout=settings.manager_timeout_seconds
            ) as response:
                raw = response.read(4_000_000)
        except urllib.error.HTTPError as exc:
            code: str | None = None
            try:
                error_body = json.loads(exc.read(2048))
                code = str(error_body.get("error", {}).get("code") or "") or None
            except (json.JSONDecodeError, AttributeError, UnicodeDecodeError):
                pass
            raise ModelProviderError(
                f"DeepSeek API 请求失败（HTTP {exc.code}）",
                status_code=exc.code,
                error_code=code,
                retryable=exc.code in {429, 500, 502, 503, 504},
            ) from exc
        except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
            raise ModelProviderError(
                "DeepSeek API 网络超时或连接失败",
                retryable=True,
            ) from exc
        latency_ms = max(0, round((time.monotonic() - started) * 1000))

        try:
            data = json.loads(raw)
            choices = data["choices"]
            choice = choices[0]
            finish_reason = choice.get("finish_reason")
            content = choice["message"]["content"]
            usage = data["usage"]
            prompt_tokens = int(usage["prompt_tokens"])
            completion_tokens = int(usage["completion_tokens"])
            total_tokens = int(usage["total_tokens"])
            cached_tokens = int(
                usage.get("prompt_cache_hit_tokens")
                or usage.get("prompt_tokens_details", {}).get("cached_tokens")
                or 0
            )
            resolved_model = str(data.get("model") or request.model)
            request_id = str(data["id"]) if data.get("id") else None
        except (
            json.JSONDecodeError,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
        ) as exc:
            raise ModelProviderError("DeepSeek 返回了无法解析的响应") from exc
        if not isinstance(content, str) or not content.strip():
            raise ModelProviderError("DeepSeek 返回了空内容")
        if finish_reason != "stop":
            raise ModelProviderError(f"DeepSeek 生成未正常完成（finish_reason={finish_reason}）")
        if min(prompt_tokens, completion_tokens, total_tokens, cached_tokens) < 0:
            raise ModelProviderError("DeepSeek 返回了无效的 token 用量")
        return ModelResult(
            content=content,
            model=resolved_model,
            request_id=request_id,
            usage=ModelUsageData(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cached_input_tokens=cached_tokens,
            ),
            latency_ms=latency_ms,
            finish_reason=finish_reason,
        )
