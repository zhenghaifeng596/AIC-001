from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

ModelRole = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ModelMessage:
    role: ModelRole
    content: str


@dataclass(frozen=True, slots=True)
class ModelRequest:
    model: str
    messages: tuple[ModelMessage, ...]
    max_output_tokens: int
    temperature: float = 0.1
    json_mode: bool = True


@dataclass(frozen=True, slots=True)
class ModelUsageData:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cached_input_tokens: int = 0


@dataclass(frozen=True, slots=True)
class ModelResult:
    content: str
    model: str
    request_id: str | None
    usage: ModelUsageData
    latency_ms: int
    finish_reason: str | None = None


class ModelProvider(Protocol):
    provider_name: str

    def generate(self, request: ModelRequest) -> ModelResult: ...


class ModelProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.retryable = retryable


class ModelCallsDisabledError(RuntimeError):
    pass
