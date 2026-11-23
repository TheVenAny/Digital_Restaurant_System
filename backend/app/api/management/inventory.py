from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.authorization import authorize_location
from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import utc_isoformat
from app.domain.inventory import Ingredient, InventoryBalance, get_inventory_balance
from app.domain.locations import Location, get_active_location
from app.domain.staff.authorization import DbAuthorizationBackend
from app.services.inventory import record_authorized_adjustment

router = APIRouter(prefix="/locations", tags=["Management", "Inventory"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class InventoryAdjustmentRequest(ApiModel):
    quantity_delta: int | None = Field(default=None, alias="quantityDelta")
    low_stock_threshold: int | None = Field(default=None, alias="lowStockThreshold")
    reason: Literal["receipt", "adjustment", "waste"] | None = None
    notes: str | None = None

    def validate_request(self) -> None:
        if self.quantity_delta is None and self.low_stock_threshold is None:
            raise ValueError("Either quantityDelta or lowStockThreshold must be provided.")
        if self.reason == "receipt" and self.quantity_delta is not None and self.quantity_delta < 0:
            raise ValueError("A stock receipt cannot reduce inventory.")
        if self.reason == "waste" and self.quantity_delta is not None and self.quantity_delta > 0:
            raise ValueError("Waste cannot increase inventory.")


class InventoryBalanceResponse(ApiModel):
    ingredient_id: str = Field(alias="ingredientId")
    ingredient_name: str = Field(alias="ingredientName")
    location_id: str = Field(alias="locationId")
    location_name: str = Field(alias="locationName")
    quantity: int
    unit: str
    low_stock_threshold: int = Field(alias="lowStockThreshold")
    updated_at: str = Field(alias="updatedAt")
    below_threshold: bool = Field(alias="belowThreshold")


def _balance_response(
    balance: InventoryBalance,
    ingredient: Ingredient,
    location: Location,
) -> InventoryBalanceResponse:
    return InventoryBalanceResponse(
        ingredient_id=ingredient.id,
        ingredient_name=ingredient.name,
        location_id=location.id,
        location_name=location.name,
        quantity=balance.quantity,
        unit=ingredient.unit_of_measure,
        low_stock_threshold=balance.low_stock_threshold,
        updated_at=balance.updated_at,
        below_threshold=balance.quantity < balance.low_stock_threshold,
    )


@router.get(
    "/{locationId}/inventory",
    response_model=list[InventoryBalanceResponse],
    summary="List location-specific ingredient balances and low-stock states",
)
async def list_inventory(
    locationId: str,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> list[InventoryBalanceResponse]:
    location = get_active_location(db, locationId)
    if location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found.")
    backend = DbAuthorizationBackend(db)
    await authorize_location(identity, location.id, "inventory.manage", backend)
    rows = db.execute(
        select(InventoryBalance, Ingredient)
        .join(Ingredient, Ingredient.id == InventoryBalance.ingredient_id)
        .where(InventoryBalance.location_id == location.id)
        .order_by(Ingredient.name, Ingredient.id)
    ).all()
    return [_balance_response(balance, ingredient, location) for balance, ingredient in rows]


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
    try:
        request.validate_request()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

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
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found.")
    ingredient = db.get(Ingredient, ingredientId)
    if ingredient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingredient not found.")

    backend = DbAuthorizationBackend(db)
    await authorize_location(identity, location.id, "inventory.manage", backend)

    if request.quantity_delta is not None:
        await record_authorized_adjustment(
            db,
            identity,
            backend,
            ingredient.id,
            location.id,
            request.quantity_delta,
            notes=request.notes,
            reason=request.reason or "adjustment",
        )

    balance = get_inventory_balance(db, ingredient.id, location.id)
    if balance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No inventory balance exists for this ingredient and location.",
        )

    if request.low_stock_threshold is not None:
        if request.low_stock_threshold < 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Low stock threshold must be non-negative.",
            )
        balance.low_stock_threshold = request.low_stock_threshold
        balance.updated_at = utc_isoformat()

    db.commit()
    return _balance_response(balance, ingredient, location)


__all__ = ["router"]
