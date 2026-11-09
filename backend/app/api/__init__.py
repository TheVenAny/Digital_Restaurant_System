from __future__ import annotations

from fastapi import APIRouter

from app.events import router as events_router

from .customers import router as customers_router
from .dining import router as dining_router
from .health import router as health_router
from .locations import router as locations_router
from .management import router as management_router
from .orders import router as orders_router
from .staff_orders import router as staff_orders_router
from .webhooks import router as webhooks_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(locations_router)
api_router.include_router(dining_router)
api_router.include_router(orders_router)
api_router.include_router(customers_router)
api_router.include_router(staff_orders_router)
api_router.include_router(management_router)
api_router.include_router(events_router)
api_router.include_router(webhooks_router)

__all__ = ["api_router"]
