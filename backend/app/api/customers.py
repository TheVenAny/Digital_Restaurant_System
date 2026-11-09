from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.customers import (
    get_customer,
    get_customer_preferences,
    save_customer_preferences,
)
from app.domain.orders.models import Order

router = APIRouter(prefix="/customers", tags=["Customers"])


class PreferencesRequest(BaseModel):
    """Request body for saving dietary preferences."""

    dietary_preferences: list[str] = []


class PreferencesResponse(BaseModel):
    """Response body for preferences."""

    dietary_preferences: dict[str, str]


class OrderHistoryItem(BaseModel):
    """Represents a single order in customer history."""

    id: str
    location_id: str
    fulfillment_method: str
    status: str
    total_minor: int
    currency: str
    created_at: str
    requested_fulfillment_at: str | None = None
    confirmed_fulfillment_at: str | None = None


class OrderHistoryResponse(BaseModel):
    """Response body for order history."""

    orders: list[OrderHistoryItem]


@router.put(
    "/me/preferences",
    response_model=PreferencesResponse,
    status_code=status.HTTP_200_OK,
    summary="Save dietary preferences for an account customer",
    description="Update a customer's dietary preferences. "
    "Preference matching is informational and never guarantees allergen safety.",
)
async def save_preferences(
    request: PreferencesRequest,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> PreferencesResponse:
    """
    Save dietary preferences for the authenticated customer.
    
    - Requires authenticated customer account
    - Preferences are informational only
    - Matching is never an allergen-safety guarantee
    - Preferences do not modify availability or restrict selection
    """
    if not identity.subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer account required",
        )

    customer = get_customer(db, identity.subject)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer account not found",
        )

    preferences_dict = {
        f"dietary_{i}": pref for i, pref in enumerate(request.dietary_preferences)
    }
    save_customer_preferences(db, identity.subject, preferences_dict)
    db.commit()

    saved = get_customer_preferences(db, identity.subject)
    return PreferencesResponse(dietary_preferences=saved)


@router.get(
    "/me/orders",
    response_model=OrderHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Review the signed-in customer's order history",
    description="Retrieve all historical orders for the authenticated customer. "
    "Current item availability information is not included.",
)
async def get_order_history(
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> OrderHistoryResponse:
    """
    Retrieve the authenticated customer's order history.
    
    - Requires authenticated customer account
    - Returns orders in reverse chronological order
    - Current menu availability is excluded
    - Customers can use history to initiate new orders for available items
    """
    if not identity.subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer account required",
        )

    customer = get_customer(db, identity.subject)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer account not found",
        )

    orders = (
        db.query(Order)
        .filter(Order.customer_id == identity.subject)
        .order_by(Order.created_at.desc())
        .all()
    )

    history_items = [
        OrderHistoryItem(
            id=order.id,
            location_id=order.location_id,
            fulfillment_method=order.fulfillment_method,
            status=order.status,
            total_minor=order.total_minor,
            currency=order.currency,
            created_at=order.created_at.isoformat(),
            requested_fulfillment_at=(
                order.requested_fulfillment_at.isoformat()
                if order.requested_fulfillment_at
                else None
            ),
            confirmed_fulfillment_at=(
                order.confirmed_fulfillment_at.isoformat()
                if order.confirmed_fulfillment_at
                else None
            ),
        )
        for order in orders
    ]

    return OrderHistoryResponse(orders=history_items)


__all__ = ["router"]
