from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="AI-COMPANY", min_length=1, max_length=100)
    app_env: Literal["development", "test", "staging", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    task_number_timezone: str = "Asia/Shanghai"
    model_max_calls_per_task: int = Field(default=10, ge=1, le=100)
    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    model_live_calls_enabled: bool = False
    model_task_budget_usd: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("10"))
    # A4 application-level budget guard. The CNY cap is the legal ceiling; the
    # FX rate is a conservative budget-conversion rate, not a live FX quote.
    model_daily_budget_cny: Decimal = Field(default=Decimal("100.00"), ge=0, le=Decimal("100"))
    model_budget_fx_reference_cny_per_usd: Decimal = Field(default=Decimal("8.00"), gt=0)
    model_budget_fx_buffer_ratio: Decimal = Field(default=Decimal("0.10"), ge=0, le=Decimal("1"))
    model_budget_estimate_buffer_ratio: Decimal = Field(
        default=Decimal("0.05"), ge=0, le=Decimal("1")
    )
    manager_max_calls_per_task: int = Field(default=2, ge=1, le=10)
    manager_max_subtasks: int = Field(default=6, ge=1, le=10)
    manager_max_output_tokens: int = Field(default=1200, ge=128, le=4000)
    manager_max_input_chars: int = Field(default=12_000, ge=1000, le=60_000)
    manager_timeout_seconds: float = Field(default=45, ge=5, le=120)
    specialist_max_output_tokens: int = Field(default=2000, ge=256, le=8000)
    specialist_max_input_chars: int = Field(default=20_000, ge=1000, le=60_000)
    # V3 tool gateway: explicit, dedicated sandbox workspace. Unset means tool
    # execution is disabled; never default this to the project source tree.
    tool_workspace_root: str | None = None
    # T2 technology-center runtime. All T2 capabilities are disabled by default.
    # These flags are enabled only in the founder-approved local/isolated T2
    # environment. The application never supplies default tool grants or a
    # default workspace.
    t2_runtime_enabled: bool = False
    t2_tool_loop_enabled: bool = False
    t2_sandbox_enabled: bool = False
    t2_sandbox_image: str | None = None
    t2_sandbox_image_id: str | None = None
    t2_sandbox_cpus: float = Field(default=1.0, ge=0.1, le=4.0)
    t2_sandbox_memory_mb: int = Field(default=256, ge=64, le=4096)
    t2_sandbox_pids_limit: int = Field(default=64, ge=8, le=512)
    t2_sandbox_tmpfs_mb: int = Field(default=32, ge=1, le=512)
    t2_sandbox_max_concurrent: int = Field(default=1, ge=1, le=4)
    t2_sandbox_max_exec_seconds: int = Field(default=60, ge=1, le=600)
    t2_tool_loop_max_model_calls_per_task: int = Field(default=10, ge=1, le=20)
    t2_tool_loop_max_tool_calls_per_task: int = Field(default=20, ge=1, le=50)
    t2_tool_loop_timeout_seconds: int = Field(default=300, ge=10, le=900)
    t2_tool_result_max_chars: int = Field(default=8000, ge=500, le=20000)
    # A5 D5-1: health/readiness settings only. The worker heartbeat is written
    # by D5-4 (not part of this change); this package only reads it.
    worker_required: bool = False
    worker_expected_id: str | None = None
    worker_heartbeat_path: str = "runtime/a5/worker_heartbeat.json"
    worker_heartbeat_stale_seconds: int = Field(default=45, ge=1, le=86400)
    worker_heartbeat_future_skew_seconds: int = Field(default=5, ge=0, le=5)
    db_readiness_connect_timeout_seconds: int = Field(default=2, ge=1, le=5)
    db_readiness_statement_timeout_ms: int = Field(default=2000, ge=100, le=5000)
    db_readiness_total_timeout_seconds: float = Field(default=3.0, ge=1, le=5)
    db_readiness_max_concurrent_requests: int = Field(default=4, ge=1, le=8)

    @field_validator("database_url")
    @classmethod
    def database_must_be_postgres(cls, value: str) -> str:
        if not value.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_must_not_be_placeholder(cls, value: str) -> str:
        if value.startswith(("replace_with", "change_me", "<")):
            raise ValueError("JWT_SECRET must contain a real random value")
        return value

    @field_validator("task_number_timezone")
    @classmethod
    def timezone_must_exist(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (KeyError, ValueError) as exc:
            raise ValueError("task_number_timezone must be a valid IANA timezone") from exc
        return value

    @field_validator("deepseek_base_url")
    @classmethod
    def api_base_must_be_https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("DEEPSEEK_BASE_URL must use HTTPS")
        return value.rstrip("/")

    @field_validator("tool_workspace_root")
    @classmethod
    def tool_workspace_must_be_absolute_and_dedicated(cls, value: str | None) -> str | None:
        if value is None:
            return None
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            raise ValueError("TOOL_WORKSPACE_ROOT must be an absolute path")
        resolved = candidate.resolve(strict=False)
        if resolved == PROJECT_ROOT:
            raise ValueError("TOOL_WORKSPACE_ROOT must not be the project source root")
        return str(resolved)

    @model_validator(mode="after")
    def live_calls_require_a_non_placeholder_key(self) -> Settings:
        if self.model_live_calls_enabled:
            if self.deepseek_api_key is None:
                raise ValueError("model_live_calls_enabled requires DEEPSEEK_API_KEY")
            secret = self.deepseek_api_key.get_secret_value().strip()
            if not secret or secret.startswith(("replace_with", "your_", "<")):
                raise ValueError("DEEPSEEK_API_KEY is missing or still a placeholder")
            if self.model_daily_budget_cny <= 0:
                raise ValueError("model_live_calls_enabled requires a positive daily CNY cap")
            if self.model_budget_fx_reference_cny_per_usd <= 0:
                raise ValueError("model_budget_fx_reference_cny_per_usd must be positive")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
