from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal


@dataclass(frozen=True, slots=True)
class ModelPrice:
    input_cache_hit_per_million: Decimal
    input_cache_miss_per_million: Decimal
    output_per_million: Decimal


# DeepSeek 官方美元价格的高峰价（conservative upper bound）。
# Source: https://api-docs.deepseek.com/quick_start/pricing/ (checked 2026-12-23)
PRICES_USD_PER_MILLION: dict[str, ModelPrice] = {
    "deepseek-flash": ModelPrice(
        input_cache_hit_per_million=Decimal("0.006"),
        input_cache_miss_per_million=Decimal("0.30"),
        output_per_million=Decimal("1.20"),
    ),
    "deepseek-v4-pro": ModelPrice(
        input_cache_hit_per_million=Decimal("0.044"),
        input_cache_miss_per_million=Decimal("1.32"),
        output_per_million=Decimal("3.96"),
    ),
}
MONEY_QUANTUM = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    input_cost_usd: Decimal
    output_cost_usd: Decimal
    total_cost_usd: Decimal


def calculate_cost_breakdown_usd(
    model: str,
    *,
    prompt_tokens: int,
    completion_tokens: int,
    cache_hit_tokens: int = 0,
) -> CostBreakdown:
    """Return conservatively rounded USD costs using peak-period prices."""

    if model not in PRICES_USD_PER_MILLION:
        raise ValueError(f"no approved price table for model: {model}")
    if prompt_tokens < 0 or completion_tokens < 0:
        raise ValueError("token counts must not be negative")
    if not 0 <= cache_hit_tokens <= prompt_tokens:
        raise ValueError("cache_hit_tokens must be between 0 and prompt_tokens")
    prices = PRICES_USD_PER_MILLION[model]
    cache_miss_tokens = prompt_tokens - cache_hit_tokens
    input_cost = (
        Decimal(cache_hit_tokens) * prices.input_cache_hit_per_million
        + Decimal(cache_miss_tokens) * prices.input_cache_miss_per_million
    ) / Decimal("1000000")
    output_cost = Decimal(completion_tokens) * prices.output_per_million / Decimal("1000000")
    rounded_input = input_cost.quantize(MONEY_QUANTUM, rounding=ROUND_CEILING)
    rounded_output = output_cost.quantize(MONEY_QUANTUM, rounding=ROUND_CEILING)
    return CostBreakdown(
        input_cost_usd=rounded_input,
        output_cost_usd=rounded_output,
        total_cost_usd=rounded_input + rounded_output,
    )


def calculate_cost_usd(
    model: str,
    *,
    prompt_tokens: int,
    completion_tokens: int,
    cache_hit_tokens: int = 0,
) -> Decimal:
    return calculate_cost_breakdown_usd(
        model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cache_hit_tokens=cache_hit_tokens,
    ).total_cost_usd


def estimate_request_max_cost_usd(
    model: str,
    messages_content: list[str],
    *,
    max_output_tokens: int,
) -> Decimal:
    """Bound input tokens by UTF-8 bytes + protocol overhead, then use peak prices."""

    input_token_upper_bound = (
        sum(len(content.encode("utf-8")) for content in messages_content) + 1024
    )
    return calculate_cost_usd(
        model,
        prompt_tokens=input_token_upper_bound,
        completion_tokens=max_output_tokens,
    )
