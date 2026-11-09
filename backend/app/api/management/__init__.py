from __future__ import annotations

from fastapi import APIRouter

from .menu import router as menu_router
from .operations import router as operations_router
from .staff import router as staff_router
from .truck_position import router as truck_position_router

router = APIRouter(prefix="/manager", tags=["Management"])
router.include_router(staff_router)
router.include_router(menu_router)
router.include_router(operations_router)
router.include_router(truck_position_router)

__all__ = ["router"]
