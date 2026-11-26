from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import ensure_utc, generate_opaque_id, utcnow
from app.domain.menu import MenuItem
from app.domain.orders.models import Order, OrderItem, OrderStatusUpdate
from app.domain.staff import StaffLocation
from app.services.meal_tracking import start_meal_prep_tracking
from app.services.operational_events import (
    publish_order_created_event,
    publish_order_status_changed_event,
)
from .orders import OrderLineInput, _serialize_order

router = APIRouter(prefix="/staff", tags=["Staff", "Orders"])


class StaffOrderStatusUpdate(BaseModel):
    status: Literal["preparing", "ready_for_pickup", "out_for_delivery", "fulfilled", "cancelled"]
    estimatedFulfillmentAt: datetime | None = Field(default=None, alias="estimatedFulfillmentAt")
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class StaffOrderCreate(BaseModel):
    locationId: str
    fulfillmentMethod: Literal["pickup", "delivery", "dine_in"]
    source: Literal["phone", "in_person"]
    items: list[OrderLineInput]
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


_ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "pending_payment": {"accepted", "cancelled"},
    "accepted": {"preparing", "ready_for_pickup", "out_for_delivery", "fulfilled", "cancelled"},
    "preparing": {"ready_for_pickup", "out_for_delivery", "fulfilled", "cancelled"},
    "ready_for_pickup": {"fulfilled", "cancelled"},
    "out_for_delivery": {"fulfilled", "cancelled"},
    "fulfilled": set(),
    "cancelled": set(),
}


def _normalize_idempotency_key(value: str | None) -> str:
    if value is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An Idempotency-Key header is required.",
        )
    key = value.strip()
    if not 16 <= len(key) <= 128:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The Idempotency-Key header must be between 16 and 128 characters.",
        )
    return key


def _require_location_access(db: Session, staff_id: str, location_id: str) -> None:
    if not staff_id or not staff_id.strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The signed-in user is not authorized to access staff fulfillment work.",
        )
    grant = db.scalar(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == staff_id)
        .where(StaffLocation.location_id == location_id)
        .where(StaffLocation.revoked_at.is_(None))
    )
    if grant is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This staff member is not authorized for the requested location.",
        )


def _serialize_order_items(order: Order) -> list[OrderItem]:
    return list(order.items)


@router.get("/queue")
async def list_staff_queue(
    locationId: str = Query(..., alias="locationId"),
    status: str | None = None,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _require_location_access(db, identity.subject, locationId)
    statement = select(Order).where(Order.location_id == locationId)
    if status:
        statement = statement.where(Order.status == status)
    statement = statement.order_by(Order.updated_at.desc(), Order.created_at.desc())
    orders = db.scalars(statement).all()
    return [_serialize_order(order) for order in orders]


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_staff_order(
    payload: StaffOrderCreate,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, object]:
    _normalize_idempotency_key(idempotency_key)
    _require_location_access(db, identity.subject, payload.locationId)

    line_items: list[OrderItem] = []
    subtotal_minor = 0
    currency = "USD"
    for item in payload.items:
        menu_item = db.get(MenuItem, item.menuItemId)
        if menu_item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Menu item '{item.menuItemId}' was not found.",
            )
        if not currency or currency == "USD":
            currency = menu_item.currency
        line_total_minor = menu_item.price_minor * item.quantity
        subtotal_minor += line_total_minor
        line_items.append(
            OrderItem(
                menu_item_id=menu_item.id,
                item_name=menu_item.name,
                item_price_minor=menu_item.price_minor,
                quantity=item.quantity,
                selected_options=[{"option_id": value} for value in item.optionIds],
                notes=item.notes,
                line_total_minor=line_total_minor,
                currency=menu_item.currency,
            )
        )

    order = Order(
        id=generate_opaque_id("ord_"),
        customer_id=identity.subject,
        guest_reference=None,
        source=payload.source,
        location_id=payload.locationId,
        fulfillment_method=payload.fulfillmentMethod,
        status="accepted",
        subtotal_minor=subtotal_minor,
        discount_minor=0,
        tax_minor=0,
        fees_minor=0,
        tip_minor=0,
        total_minor=subtotal_minor,
        currency=currency,
        items=line_items,
    )
    db.add(order)
    db.flush()

    # Staff orders are accepted immediately, so meal tracking starts now.
    start_meal_prep_tracking(db, order)

    db.add(
        OrderStatusUpdate(
            order_id=order.id,
            previous_status="pending_payment",
            new_status="accepted",
            actor=identity.subject,
            source="staff",
            customer_visible=True,
        )
    )
    
    # Publish events for order creation and status change
    publish_order_created_event(db, order)
    publish_order_status_changed_event(db, order, "pending_payment")
    
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.post("/orders/{orderId}/status")
async def update_staff_order_status(
    orderId: str,
    payload: StaffOrderStatusUpdate,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    order = db.get(Order, orderId, with_for_update=True)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )
    _require_location_access(db, identity.subject, order.location_id)

    allowed = _ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Status transition from '{order.status}' to '{payload.status}' is not valid.",
        )

    previous_status = order.status
    order.status = payload.status
    if payload.estimatedFulfillmentAt is not None:
        order.confirmed_fulfillment_at = ensure_utc(payload.estimatedFulfillmentAt)
    order.updated_at = utcnow()

    # Ensure meal tracking exists for orders entering the kitchen (idempotent).
    if payload.status == "preparing":
        start_meal_prep_tracking(db, order)

    db.add(
        OrderStatusUpdate(
            order_id=order.id,
            previous_status=previous_status,
            new_status=payload.status,
            actor=identity.subject,
            source="staff",
            customer_visible=True,
        )
    )
    
    # Publish event for order status change
    publish_order_status_changed_event(db, order, previous_status)
    
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


__all__ = ["router"]
