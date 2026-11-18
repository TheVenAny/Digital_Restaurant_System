from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.orders.models import Order, OrderItem, OrderStatusUpdate, Payment
from app.domain.orders.webhooks import ProcessedPaymentWebhook
from app.integrations.payments import PaymentGateway
from app.services.inventory import consume_ingredients_for_order
from app.services.meal_tracking import start_meal_prep_tracking
from app.services.operational_events import (
    publish_order_payment_changed_event,
    publish_order_status_changed_event,
)


class PaymentWebhookError(ValueError):
    """A verified provider event cannot be safely applied to a payment."""


def _event_object(event: Mapping[str, Any]) -> Mapping[str, Any]:
    data = event.get("data")
    if not isinstance(data, Mapping):
        return {}
    payment_object = data.get("object")
    return payment_object if isinstance(payment_object, Mapping) else {}


def process_payment_webhook(
    db: Session,
    *,
    provider: str,
    event: Mapping[str, Any],
    gateway: PaymentGateway,
) -> bool:
    """Apply one verified provider event; return False for an already processed event."""
    event_id = event.get("id")
    if not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 128:
        raise PaymentWebhookError("Payment event must include a valid event ID.")
    if gateway.provider_name != provider:
        raise PaymentWebhookError("Payment provider does not match the configured gateway.")

    try:
        outcome = gateway.normalize_outcome(event)
    except (TypeError, ValueError) as exc:
        raise PaymentWebhookError("Payment event has an invalid outcome.") from exc

    payment_reference = outcome.get("provider_payment_reference")
    amount_minor = outcome.get("amount_minor")
    currency = outcome.get("currency")
    payment_status = outcome.get("status")
    if (
        not isinstance(payment_reference, str)
        or not payment_reference.strip()
        or payment_reference == "unknown"
        or isinstance(amount_minor, bool)
        or not isinstance(amount_minor, int)
        or amount_minor < 0
        or not isinstance(currency, str)
        or len(currency) != 3
        or payment_status not in {"paid", "failed", "authorized", "requires_action"}
    ):
        raise PaymentWebhookError("Payment event is missing valid payment details.")

    metadata = _event_object(event).get("metadata")
    event_order_id = metadata.get("order_id") if isinstance(metadata, Mapping) else None
    if event_order_id is not None and not isinstance(event_order_id, str):
        raise PaymentWebhookError("Payment event has an invalid order reference.")

    try:
        with db.begin():
            db.add(
                ProcessedPaymentWebhook(
                    id=f"pwe_{uuid4().hex}",
                    provider=provider,
                    provider_event_id=event_id,
                )
            )
            db.flush()

            payment = db.scalar(
                select(Payment)
                .where(
                    Payment.provider == provider,
                    Payment.provider_payment_reference == payment_reference,
                )
                .with_for_update()
            )
            if payment is None:
                raise PaymentWebhookError("Payment reference was not found.")
            if event_order_id is not None and event_order_id != payment.order_id:
                raise PaymentWebhookError("Payment event order does not match the payment.")

            order = db.scalar(
                select(Order).where(Order.id == payment.order_id).with_for_update()
            )
            if order is None:
                raise PaymentWebhookError("Payment order was not found.")
            if (
                amount_minor != payment.amount_minor
                or amount_minor != order.total_minor
                or currency.upper() != payment.currency
                or currency.upper() != order.currency
            ):
                raise PaymentWebhookError("Payment amount or currency does not match the order.")

            previous_payment_status = payment.status
            previous_order_status = order.status
            
            if payment_status == "paid":
                payment.status = "paid"
                if order.status == "pending_payment":
                    order.status = "accepted"
                    order.status_updates.append(
                        OrderStatusUpdate(
                            previous_status=previous_order_status,
                            new_status="accepted",
                            actor=f"payment:{provider}",
                            source="system",
                        )
                    )
                    
                    db.flush()
                    
                    order_items = db.scalars(
                        select(OrderItem).where(OrderItem.order_id == order.id)
                    ).all()
                    
                    menu_items_with_quantities = [
                        (item.menu_item_id, item.quantity) for item in order_items
                    ]
                    
                    try:
                        consume_ingredients_for_order(
                            db,
                            menu_items_with_quantities,
                            order.location_id,
                            order.id,
                        )
                    except ValueError as exc:
                        raise PaymentWebhookError(
                            f"Cannot accept order: {str(exc)}"
                        ) from exc

                    start_meal_prep_tracking(db, order)
            elif payment_status == "failed":
                if payment.status != "paid":
                    payment.status = "failed"
            elif payment_status == "authorized" and payment.status not in {"paid", "failed"}:
                payment.status = "authorized"

            if payment.status != previous_payment_status:
                payment.provider_metadata = gateway.sanitize_metadata(
                    {
                        **(payment.provider_metadata or {}),
                        **(outcome.get("provider_metadata") or {}),
                    }
                )
                # Publish payment_changed event
                publish_order_payment_changed_event(db, order)
            
            # If order status changed, publish order status_changed event
            if order.status != previous_order_status:
                publish_order_status_changed_event(db, order, previous_order_status)
        
        return True
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(
            select(ProcessedPaymentWebhook).where(
                ProcessedPaymentWebhook.provider == provider,
                ProcessedPaymentWebhook.provider_event_id == event_id,
            )
        )
        if duplicate is not None:
            return False
        raise


__all__ = ["PaymentWebhookError", "process_payment_webhook"]

