from __future__ import annotations

import secrets
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, JwtSettings, decode_access_token
from app.db.session import get_db
from app.domain.common import ensure_utc, generate_opaque_id, utc_isoformat
from app.domain.locations import get_active_location
from app.domain.orders.models import Order, OrderStatusUpdate, Payment
from app.services.fulfillment import FulfillmentValidationError
from app.services.inventory import consume_ingredients_for_order
from app.services.meal_tracking import serialize_meal_prep, start_meal_prep_tracking
from app.services.operational_events import (
    publish_order_created_event,
    publish_order_payment_changed_event,
    publish_order_status_changed_event,
)
from app.services.orders import CheckoutValidationError, build_checkout_order_items, validate_checkout
from app.services.rewards import apply_reward_to_order

router = APIRouter(tags=["Orders"])


class OrderLineInput(BaseModel):
    menuItemId: str
    quantity: int = Field(default=1, ge=1, le=50)
    unitPriceMinor: int | None = Field(default=None, ge=0)
    optionIds: list[str] = Field(default_factory=list)
    notes: str | None = None
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class CreateOrderRequest(BaseModel):
    locationId: str
    fulfillmentMethod: Literal["pickup", "delivery"]
    requestedFulfillmentAt: datetime | None = None
    deliveryAddress: str | None = Field(default=None, max_length=500)
    deliveryLatitude: float | None = Field(default=None, ge=-90, le=90)
    deliveryLongitude: float | None = Field(default=None, ge=-180, le=180)
    items: list[OrderLineInput]
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    @model_validator(mode="after")
    def validate_delivery_coordinates(self) -> CreateOrderRequest:
        if (self.deliveryLatitude is None) != (self.deliveryLongitude is None):
            raise ValueError("Delivery latitude and longitude must be provided together.")
        return self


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


def _load_auth_identity(request: Request) -> AuthIdentity | None:
    auth_header = request.headers.get("authorization")
    if auth_header is None or not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    settings = JwtSettings.from_environment()
    return decode_access_token(token, settings)


def _authorize_order_access(
    *,
    request: Request,
    order: Order,
) -> AuthIdentity | None:
    token_header = request.headers.get("x-order-access-token")
    if token_header is not None and token_header.strip() == (order.guest_reference or "").strip():
        return AuthIdentity(subject=order.guest_reference or order.id, claims={"scope": "guest_order"})

    identity = _load_auth_identity(request)
    if identity is None:
        return None
    if order.customer_id is not None and identity.subject == order.customer_id:
        return identity
    if order.customer_id is None and order.guest_reference is not None and identity.subject == order.guest_reference:
        return identity
    return None


def _order_status_from_payment(order: Order) -> str:
    if order.payments:
        last_payment = order.payments[-1]
        return last_payment.status
    return "requires_action"


def _serialize_order(order: Order, *, include_tracking_token: bool = False) -> dict[str, Any]:
    location_name = order.location_id
    items: list[dict[str, Any]] = []
    for item in order.items:
        meal_tracking = serialize_meal_prep(item, order_status=order.status)
        items.append(
            {
                "menuItemId": item.menu_item_id,
                "quantity": item.quantity,
                "name": item.item_name,
                "notes": item.notes,
                "optionIds": [
                    str(choice.get("option_id") or choice.get("id") or choice.get("optionId") or choice.get("value") or "")
                    for choice in item.selected_options
                    if isinstance(choice, dict)
                ],
                "optionLabels": [
                    choice["name"] for choice in item.selected_options
                    if isinstance(choice, dict) and choice.get("name")
                ],
                "prepStatus": meal_tracking["prepStatus"],
                "prepSteps": meal_tracking["prepSteps"],
            }
        )
    payload: dict[str, Any] = {
        "id": order.id,
        "locationId": order.location_id,
        "locationName": location_name,
        "fulfillmentMethod": order.fulfillment_method,
        "status": order.status,
        "paymentStatus": _order_status_from_payment(order),
        "items": items,
        "total": {"amountMinor": order.total_minor, "currency": order.currency},
        "updatedAt": utc_isoformat(order.updated_at),
        "estimateMinutes": order.estimate_minutes,
        "estimatedFulfillmentAt": (
            utc_isoformat(order.confirmed_fulfillment_at)
            if order.confirmed_fulfillment_at is not None
            else None
        ),
        "paymentAction": None,
    }
    if include_tracking_token and order.guest_reference:
        payload["trackingAccessToken"] = order.guest_reference
    if order.payments:
        payload["paymentAction"] = {"type": "checkout_redirect", "redirectUrl": f"https://checkout.example.invalid/{order.id}"}
    return payload


@router.post(
    "/orders",
    status_code=status.HTTP_201_CREATED,
    summary="Submit an online order for server-side validation and payment",
)
async def create_order(
    payload: CreateOrderRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    key = _normalize_idempotency_key(idempotency_key)
    location = get_active_location(db, payload.locationId)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found.",
        )

    order_items = [item.model_dump(by_alias=True, exclude_none=True) for item in payload.items]
    requested_fulfillment_at = (
        ensure_utc(payload.requestedFulfillmentAt)
        if payload.requestedFulfillmentAt is not None
        else None
    )
    try:
        totals = validate_checkout(
            items=order_items,
            location=location,
            location_id=payload.locationId,
            fulfillment_method=payload.fulfillmentMethod,
            requested_fulfillment_at=requested_fulfillment_at,
            delivery_address=payload.deliveryAddress,
            delivery_latitude=payload.deliveryLatitude,
            delivery_longitude=payload.deliveryLongitude,
            db=db,
        )
    except FulfillmentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": str(exc), "alternatives": exc.alternatives},
        ) from exc
    except CheckoutValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    identity = _load_auth_identity(request)

    order_items = build_checkout_order_items(totals)

    order = Order(
        id=generate_opaque_id("ord_"),
        customer_id=identity.subject if identity is not None else None,
        guest_reference=secrets.token_urlsafe(32),
        location_id=payload.locationId,
        fulfillment_method=payload.fulfillmentMethod,
        requested_fulfillment_at=requested_fulfillment_at,
        delivery_address=payload.deliveryAddress,
        status="pending_payment",
        subtotal_minor=totals.subtotal_minor,
        discount_minor=totals.discount_minor,
        tax_minor=totals.tax_minor,
        fees_minor=totals.fees_minor,
        tip_minor=totals.tip_minor,
        total_minor=totals.total_minor,
        currency=totals.currency,
        items=order_items,
    )
    db.add(order)
    db.flush()

    payment = Payment(
        order_id=order.id,
        provider="stripe",
        provider_payment_reference=f"checkout_{order.id}",
        amount_minor=order.total_minor,
        currency=order.currency,
        status="requires_action",
        idempotency_key=key,
    )
    db.add(payment)
    
    # Publish event for order creation
    publish_order_created_event(db, order)
    
    db.commit()
    db.refresh(order)

    response = _serialize_order(order, include_tracking_token=True)
    response["paymentAction"] = {"type": "checkout_redirect", "redirectUrl": f"https://checkout.example.invalid/{order.id}"}
    return response


@router.get(
    "/orders/{orderId}",
    summary="Get current order progress and estimate",
)
async def get_order(
    orderId: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    order = db.get(Order, orderId)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return _serialize_order(order)


class SimulatePaymentRequest(BaseModel):
    outcome: Literal["paid", "failed"] = "paid"
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


@router.post(
    "/orders/{orderId}/payment/simulate",
    status_code=status.HTTP_200_OK,
    summary="Simulate the hosted payment outcome for an order (demo/testing)",
)
async def simulate_order_payment(
    orderId: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    payload: SimulatePaymentRequest | None = None,
) -> dict[str, Any]:
    """Complete the hosted payment flow without a real payment provider.

    Marks the latest payment as paid (or failed) and, on success, transitions
    the order from pending_payment to accepted so the customer can track it.
    """
    order = db.get(Order, orderId)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    if _authorize_order_access(request=request, order=order) is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The order access token or active bearer identity is required.",
        )

    if not order.payments:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The order has no payment to simulate.",
        )

    payment = order.payments[-1]
    if payment.status == "paid":
        # Already completed; keep the endpoint idempotent.
        return _serialize_order(order)

    outcome = payload.outcome if payload is not None else "paid"
    previous_order_status = order.status

    if outcome == "paid":
        payment.status = "paid"
        if order.status == "pending_payment":
            order.status = "accepted"
            order.status_updates.append(
                OrderStatusUpdate(
                    previous_status=previous_order_status,
                    new_status="accepted",
                    actor="payment:simulated",
                    source="system",
                )
            )
            db.flush()
            try:
                consume_ingredients_for_order(
                    db,
                    [(item.menu_item_id, item.quantity) for item in order.items],
                    order.location_id,
                    order.id,
                )
            except ValueError as exc:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot accept order: {exc}",
                ) from exc
            start_meal_prep_tracking(db, order)
    else:
        payment.status = "failed"

    publish_order_payment_changed_event(db, order)
    if order.status != previous_order_status:
        publish_order_status_changed_event(db, order, previous_order_status)

    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.put(
    "/orders/{orderId}/rewards",
    status_code=status.HTTP_200_OK,
    summary="Apply an eligible reward before payment",
)
async def apply_order_reward(
    orderId: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    body: dict[str, Any] = Body(...),
) -> dict[str, Any]:
    """
    Apply an eligible reward to an order and return the updated order summary
    with the server-calculated discount applied.
    """
    order = db.get(Order, orderId)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    identity = _load_auth_identity(request)
    if identity is None or identity.subject != order.customer_id:
        if _authorize_order_access(request=request, order=order) is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The order access token or active bearer identity is required.",
            )

    reward_id = body.get("rewardId", "").strip() if isinstance(body, dict) else ""
    if not reward_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A rewardId is required.",
        )

    if order.status != "pending_payment":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reward is not eligible or the order is no longer editable",
        )

    result = apply_reward_to_order(
        db=db,
        customer_id=order.customer_id,
        reward_id=reward_id,
        order_id=order.id,
        order_total_minor=order.subtotal_minor,
    )

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=result.error_reason
            or "Reward is not eligible or the order is no longer editable",
        )

    order.discount_minor = result.discount_minor
    order.total_minor = max(
        0,
        order.subtotal_minor
        - result.discount_minor
        + order.tax_minor
        + order.fees_minor,
    )
    if order.payments:
        order.payments[-1].amount_minor = order.total_minor
    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "id": order.id,
        "subtotal": {
            "amountMinor": order.subtotal_minor,
            "currency": order.currency,
        },
        "rewardDiscount": {
            "amountMinor": order.discount_minor,
            "currency": order.currency,
        },
        "total": {
            "amountMinor": order.total_minor,
            "currency": order.currency,
        },
        "appliedRewardId": reward_id,
    }


@router.put(
    "/orders/{orderId}/notifications",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Set customer-selected email or text updates for an order",
)
async def update_order_notifications(
    orderId: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    body: dict[str, Any] = Body(...),
) -> Response:
    order = db.get(Order, orderId)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    if _authorize_order_access(request=request, order=order) is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The order access token or active bearer identity is required.",
        )

    channels = body.get("channels", []) if isinstance(body, dict) else []
    if not isinstance(channels, list):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Channels must be a list of 'email' or 'text'.",
        )
    valid_channels = {"email", "text"}
    for channel in channels:
        if channel not in valid_channels:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unsupported notification channel.",
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
