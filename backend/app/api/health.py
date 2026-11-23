from __future__ import annotations

import asyncio
import os
from collections.abc import Callable

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import text

from app.db.config import get_engine

router = APIRouter(tags=["core"])


def _check_database() -> None:
    engine = get_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()


def _check_redis() -> None:
    client = Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        client.ping()
    finally:
        client.close()


async def _run_check(check: Callable[[], None]) -> bool:
    try:
        await asyncio.to_thread(check)
    except Exception:
        return False
    return True


@router.get("/health", summary="Health check", response_model=dict[str, object])
async def health_check() -> dict[str, object]:
    """Return a process-only liveness signal for infrastructure probes."""
    return {"status": "ok", "service": "restaurant-api", "healthy": True}


@router.get("/ready", summary="Readiness check", response_model=dict[str, object])
async def readiness_check() -> dict[str, object] | JSONResponse:
    """Report whether PostgreSQL and Redis are reachable before receiving traffic."""
    database_ready, redis_ready = await asyncio.gather(
        _run_check(_check_database),
        _run_check(_check_redis),
    )
    checks = {"database": database_ready, "redis": redis_ready}
    if all(checks.values()):
        return {
            "status": "ready",
            "service": "restaurant-api",
            "checks": checks,
        }
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "not_ready",
            "service": "restaurant-api",
            "checks": checks,
        },
    )
