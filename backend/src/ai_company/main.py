from __future__ import annotations

import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ai_company import __version__
from ai_company.api.router import api_router
from ai_company.api.routes import model_budget
from ai_company.config import Settings, get_settings
from ai_company.db.session import create_database_engine, create_session_factory
from ai_company.llm.base import ModelProvider
from ai_company.llm.deepseek import DeepSeekProvider


def _json_safe_validation_value(value: Any) -> Any:
    """Make validation-error context serializable without NaN/Infinity values."""

    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe_validation_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe_validation_value(item) for item in value]
    return value


def create_app(
    settings: Settings | None = None,
    model_provider: ModelProvider | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    engine = create_database_engine(app_settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title=app_settings.app_name,
        description="AI-COMPANY FastAPI 后端基础。当前只提供认证、智能体、任务与日志接口。",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.model_provider = model_provider or DeepSeekProvider(app_settings)
    app.include_router(api_router, prefix=app_settings.api_v1_prefix)
    # A4 budget routes are registered here rather than editing api/router.py,
    # which is covered by the accepted A3 SHA256 manifest.
    app.include_router(model_budget.router, prefix=app_settings.api_v1_prefix)

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request
        errors = _json_safe_validation_value(exc.errors())
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "name": app_settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": f"{app_settings.api_v1_prefix}/health",
        }

    return app
