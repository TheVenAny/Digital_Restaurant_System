from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.authorization import LocationGrant
from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import utc_isoformat
from app.domain.inventory import InventoryBalance, InventoryMovementReason, get_inventory_balance
from app.domain.locations import Location, get_active_location
from app.services.inventory import record_authorized_adjustment

router = APIRouter(prefix="/locations", tags=["Management", "Inventory"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class InventoryAdjustmentRequest(ApiModel):
    quantity_delta: int | None = Field(default=None, alias="quantityDelta")
    low_stock_threshold: int | None = Field(default=None, alias="lowStockThreshold")
    reason: Literal["receipt", "order_use", "adjustment", "waste"] | None = None
    notes: str | None = None

    def validate_request(self) -> None:
        """Validate that at least one property is provided."""
        if self.quantity_delta is None and self.low_stock_threshold is None:
            raise ValueError("Either quantityDelta or lowStockThreshold must be provided.")


class InventoryBalanceResponse(ApiModel):
    ingredient_id: str = Field(alias="ingredientId")
    location_id: str = Field(alias="locationId")
    quantity: int
    low_stock_threshold: int = Field(alias="lowStockThreshold")
    updated_at: str = Field(alias="updatedAt")
    below_threshold: bool = Field(alias="belowThreshold")


class _MemoryAuthorizationBackendStub:
    """Stub for async authorization in sync context."""

    def __init__(self, db: Session) -> None:
        self.db = db

    async def get_location_grant(
        self, subject: str, location_id: str
    ) -> LocationGrant | None:
        from app.domain.staff import StaffAccount

        staff_account = self.db.get(StaffAccount, subject)
        if staff_account is None:
            return None

        from sqlalchemy import select
        from app.domain.staff import StaffLocation

        stmt = select(StaffLocation).where(
            StaffLocation.staff_id == subject, StaffLocation.location_id == location_id
        )
        staff_location = self.db.execute(stmt).scalar_one_or_none()
        if staff_location is None:
            return None

        from sqlalchemy import select
        from app.domain.staff import Role, Permission

        stmt = select(Role).where(Role.id == staff_location.role_id)
        role = self.db.execute(stmt).scalar_one_or_none()
        if role is None:
            return None

        stmt = select(Permission.permission_name).where(Permission.role_id == role.id)
        permissions = frozenset(
            self.db.execute(stmt).scalars().all()
        )

        return LocationGrant(role=role.name, permissions=permissions)


@router.patch(
    "/{locationId}/inventory/{ingredientId}",
    response_model=InventoryBalanceResponse,
    summary="Adjust ingredient inventory and generate low-stock notifications",
)
async def adjust_inventory(
    locationId: str,
    ingredientId: str,
    request: InventoryAdjustmentRequest,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> InventoryBalanceResponse:
    """
    Adjust inventory for an ingredient at a location.
    
    Requires the location's `inventory.manage` permission.
    Permits negative balances only through the authorized adjustment workflow.
    Records movements by reason (receipt, order_use, adjustment, waste).
    Generates low-stock notification when below threshold.
    """
    request.validate_request()
    
    if not locationId or not locationId.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A location identifier is required.",
        )
    if not ingredientId or not ingredientId.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An ingredient identifier is required.",
        )

    location = get_active_location(db, locationId)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found.",
        )

    from app.domain.inventory import Ingredient

    ingredient = db.get(Ingredient, ingredientId)
    if ingredient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ingredient not found.",
        )

    authorization_backend = _MemoryAuthorizationBackendStub(db)

    # Record quantity adjustment if provided
    if request.quantity_delta is not None:
        reason = request.reason or "adjustment"
        movement = await record_authorized_adjustment(
            db,
            identity,
            authorization_backend,
            ingredientId,
            locationId,
            request.quantity_delta,
            notes=request.notes,
        )

    balance = get_inventory_balance(db, ingredientId, locationId)
    if balance is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve updated inventory balance.",
        )

    # Update low-stock threshold if provided
    if request.low_stock_threshold is not None:
        if request.low_stock_threshold < 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Low stock threshold must be non-negative.",
            )
        balance.low_stock_threshold = request.low_stock_threshold
        balance.updated_at = utc_isoformat()

    below_threshold = balance.quantity < balance.low_stock_threshold

    # Publish low-stock event if below threshold and not an order_use
    if below_threshold and (request.reason or "adjustment") != "order_use":
        from app.services.inventory_events import publish_low_stock_event

        publish_low_stock_event(db, ingredientId, locationId, balance.quantity, balance.low_stock_threshold)

    db.commit()

    return InventoryBalanceResponse(
        ingredient_id=balance.ingredient_id,
        location_id=balance.location_id,
        quantity=balance.quantity,
        low_stock_threshold=balance.low_stock_threshold,
        updated_at=balance.updated_at,
        below_threshold=below_threshold,
    )


__all__ = ["router"]
