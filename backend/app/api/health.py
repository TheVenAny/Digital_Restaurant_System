from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["core"])


@router.get("/health", summary="Health check", response_model=dict[str, object])
async def health_check() -> dict[str, object]:
    """Return a lightweight readiness signal for infrastructure probes."""
    return {"status": "ok", "service": "restaurant-api", "healthy": True}


@router.get("/ready", summary="Readiness check", response_model=dict[str, object])
async def readiness_check() -> dict[str, object]:
    """Return a readiness signal that the API is accepting traffic."""
    return {"status": "ready", "service": "restaurant-api"}
