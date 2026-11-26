from __future__ import annotations

import os
import secrets
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, JwtSettings, decode_access_token, issue_order_events_token
from app.db.session import get_db
from app.domain.common import ensure_utc, generate_opaque_id, utc_isoformat
from app.domain.locations import get_active_location
from app.domain.orders.models import Order, OrderStatusUpdate, Payment
from app.integrations.payments import StripeHostedCheckoutGateway
from app.services.fulfillment import FulfillmentValidationError
from app.services.inventory import consume_ingredients_for_order
from app.services.meal_tracking import serialize_meal_prep, start_meal_prep_tracking
from app.services.operational_events import (
    publish_order_created_event,
    publish_order_payment_changed_event,
    publish_order_status_changed_event,
)
from app.services.order_notifications import (
    OrderNotificationSelection,
    notification_destinations,
    set_order_notifications,
    verify_order_notification,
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
    notifications: OrderNotificationSelection | None = None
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
    if token_header and order.guest_reference and secrets.compare_digest(
        token_header.strip().encode(), order.guest_reference.encode()
    ):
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


def _local_checkout_enabled() -> bool:
    return (
        os.getenv("APP_ENV", "").strip().lower() in {"development", "test"}
        and os.getenv("LOCAL_TEST_CHECKOUT", "").strip().lower() == "true"
    )


def _is_local_payment(order: Order, payment: Payment) -> bool:
    return payment.provider_payment_reference == f"checkout_{order.id}"


def _stripe_sandbox_gateway() -> StripeHostedCheckoutGateway | None:
    if os.getenv("APP_ENV", "").strip().lower() not in {"development", "test"}:
        return None
    key = os.getenv("STRIPE_SANDBOX_SECRET_KEY", "").strip()
    if not key:
        return None
    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
    if not key.startswith("sk_test_") or not webhook_secret.startswith("whsec_"):
        raise HTTPException(status_code=503, detail="Stripe sandbox credentials are incomplete.")
    return StripeHostedCheckoutGateway(api_key=key)


@router.get("/checkout/sandbox/return", include_in_schema=False)
def stripe_sandbox_return() -> PlainTextResponse:
    return PlainTextResponse(
        "Return to the restaurant app and check your order status.",
        headers={"Cache-Control": "no-store"},
    )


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
    if order.status == "pending_payment" and order.payments:
        if _local_checkout_enabled() and _is_local_payment(order, order.payments[-1]):
            payload["paymentAction"] = {"type": "local_test_checkout"}
        elif _is_local_payment(order, order.payments[-1]):
            payload["message"] = "Online payment is currently unavailable."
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
    if payload.notifications is not None:
        try:
            notification_destinations(payload.notifications)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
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
    gateway = _stripe_sandbox_gateway()
    checkout = None
    if gateway is not None:
        return_url = os.getenv("STRIPE_SANDBOX_RETURN_URL") or (
            "http://localhost:8000/api/v1/checkout/sandbox/return"
        )
        try:
            checkout = await run_in_threadpool(
                gateway.create_checkout_session,
                order_id=order.id,
                amount_minor=order.total_minor,
                currency=order.currency,
                success_url=return_url,
                cancel_url=return_url,
            )
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(
                status_code=503, detail="Stripe sandbox checkout is unavailable."
            ) from exc
        if not checkout.provider_reference.startswith("cs_test_") or not checkout.checkout_url:
            raise HTTPException(
                status_code=503, detail="Stripe sandbox did not return a checkout session."
            )

    db.add(order)
    db.flush()
    if payload.notifications is not None:
        set_order_notifications(db, order, payload.notifications)
    payment = Payment(
        order_id=order.id,
        provider="stripe",
        provider_payment_reference=(
            checkout.provider_reference if checkout is not None else f"checkout_{order.id}"
        ),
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
    if checkout is not None:
        response["paymentAction"] = {"type": "checkout_redirect", "redirectUrl": checkout.checkout_url}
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


@router.post("/orders/{orderId}/tracking/events-token")
def create_order_events_token(
    orderId: str,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    order = db.get(Order, orderId)
    if order is None or not order.guest_reference or _authorize_order_access(
        request=request, order=order
    ) is None:
        raise HTTPException(status_code=403, detail="Private order access is required.")
    response.headers["Cache-Control"] = "no-store"
    return {"accessToken": issue_order_events_token(order.id, order.guest_reference)}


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
    if not _local_checkout_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    order = db.get(Order, orderId, with_for_update=True)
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
    if not _is_local_payment(order, payment):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This payment cannot be simulated.")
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
    if order.payments and not _is_local_payment(order, order.payments[-1]):
        raise HTTPException(status_code=409, detail="A hosted checkout already exists for this order.")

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
    body: OrderNotificationSelection,
) -> Response:
    order = db.get(Order, orderId, with_for_update=True)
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

    try:
        set_order_notifications(db, order, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class VerifyNotificationDestination(BaseModel):
    token: str = Field(max_length=97)


@router.get("/orders/notifications/verify", response_class=HTMLResponse)
def notification_confirmation_page() -> HTMLResponse:
    # The fragment keeps the token out of HTTP access logs. Require a deliberate click.
    return HTMLResponse(
        """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Confirm order updates</title>
<main>
  <h1>Confirm order updates</h1>
  <button type="button" id="confirm">Confirm</button>
  <p id="result" role="status"></p>
</main>
<script>
const token = location.hash.slice(1);
history.replaceState(null, '', location.pathname);
const button = document.getElementById('confirm');
const result = document.getElementById('result');
button.onclick = async () => {
  button.disabled = true;
  try {
    const response = await fetch(location.pathname, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({token}),
    });
    result.textContent = response.ok ? 'Order updates confirmed.' : 'This confirmation link is invalid or expired.';
  } catch {
    result.textContent = 'Could not confirm. Please try again.';
    button.disabled = false;
  }
};
</script>
</html>""",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.post("/orders/notifications/verify", status_code=status.HTTP_204_NO_CONTENT)
def confirm_notification_destination(
    body: VerifyNotificationDestination, db: Annotated[Session, Depends(get_db)]
) -> Response:
    if not verify_order_notification(db, body.token):
        raise HTTPException(status_code=404, detail="Confirmation link is invalid or expired.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
