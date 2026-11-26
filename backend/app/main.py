from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.types import ASGIApp

from app.api import api_router
from app.events import (
    DEFAULT_EVENT_STORE,
    SubscriptionAuthorizer,
    WebSocketSubscriptionManager,
    run_event_runtime,
)
from app.events.authorization import authorize_subscription as authorize_event_subscription

__all__ = ["DomainError", "app", "create_app"]


class DomainError(ValueError):
    """Raised when a business rule reject an operation."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        code: str = "domain_error",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class StructuredLogFormatter(logging.Formatter):
    """Emit JSON-structured log entries with request metadata when present."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in (
            "method",
            "path",
            "status_code",
            "duration_ms",
            "code",
            "detail",
            "errors",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload, default=str)


def _build_logger() -> logging.Logger:
    logger = logging.getLogger("restaurant.system")
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredLogFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = _build_logger()


class RestaurantApp(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        configured_origins = [
            origin.strip()
            for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
            if origin.strip()
        ]
        app_env = os.getenv("APP_ENV", "development").strip().lower()
        local_origin_regex = (
            r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"
            if app_env != "production" and not configured_origins
            else None
        )
        return CORSMiddleware(
            super().build_middleware_stack(),
            allow_origins=configured_origins,
            allow_origin_regex=local_origin_regex,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )


def create_app(
    *,
    authorize_subscription: SubscriptionAuthorizer | None = None,
    event_runtime_enabled: bool | None = None,
) -> FastAPI:
    if authorize_subscription is None:
        authorize_subscription = authorize_event_subscription
    if event_runtime_enabled is None:
        runtime_setting = os.getenv("EVENT_RUNTIME_ENABLED", "true").strip().lower()
        if runtime_setting not in {"true", "false", "1", "0"}:
            raise ValueError("EVENT_RUNTIME_ENABLED must be true or false.")
        event_runtime_enabled = runtime_setting in {"true", "1"}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.events_manager = WebSocketSubscriptionManager()
        app.state.event_store = DEFAULT_EVENT_STORE
        app.state.authorize_subscription = authorize_subscription
        if event_runtime_enabled:
            runtime = asyncio.create_task(run_event_runtime(app))
            app.state.event_runtime = runtime
            try:
                yield
            finally:
                runtime.cancel()
                await asyncio.gather(runtime, return_exceptions=True)
        else:
            yield

    app = RestaurantApp(
        title="Restaurant Digital Platform",
        version="1.0.0",
        description="API for ordering, staff operations, and operational coordination.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.state.logger = logger

    @app.middleware("http")
    async def log_requests(request: Request, call_next: Callable[[Request], Any]) -> Any:
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "http_request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": elapsed_ms,
            },
        )
        return response

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        logger.warning(
            "domain_error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "code": exc.code,
                "detail": exc.message,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "request_validation_error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "errors": exc.errors(),
            },
        )
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError) -> JSONResponse:
        logger.warning(
            "validation_error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "errors": exc.errors(),
            },
        )
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"message": "Restaurant Digital Platform API"}

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
