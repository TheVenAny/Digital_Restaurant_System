"""Publish authorized order, location-availability, and truck-position changes through events.

This module handles the publication of WebSocket events for operational changes:
- Order status changes (authorized to customers and location staff)
- Location availability changes (authorized to customers and staff)
- Truck position/coordinate changes (authorized to customers and staff)

Events are published after database transaction commits with:
- Stable event IDs for deduplication
- Per-resource ordering preservation
- POST-commit publication with outbox reliability
- REST recovery capability through event queries
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utc_isoformat, utcnow
from app.domain.locations import Location
from app.domain.orders.models import Order, OrderStatusUpdate
from app.events.outbox import DEFAULT_EVENT_STORE, EventEnvelope
from app.services.order_notifications import enqueue_order_notifications


def publish_order_status_changed_event(
    session: Session, order: Order, previous_status: str
) -> EventEnvelope:
    """Publish an order.status_changed event after status update.

    Args:
        session: SQLAlchemy session for event storage
        order: The Order object with updated status
        previous_status: The previous status before this change

    Returns:
        EventEnvelope with the published event details

    Raises:
        ValueError: If order is invalid or missing required fields
    """
    if order.id is None or not order.id.strip():
        raise ValueError("Order must have a valid ID to publish status-changed events.")
    if order.location_id is None or not order.location_id.strip():
        raise ValueError("Order must have a location ID to publish status-changed events.")

    data = {
        "status": order.status,
    }
    if order.confirmed_fulfillment_at is not None:
        data["estimatedFulfillmentAt"] = utc_isoformat(order.confirmed_fulfillment_at)

    return DEFAULT_EVENT_STORE.append(
        session,
        "order.status_changed",
        "order",
        order.id,
        location_id=order.location_id,
        data=data,
        occurred_at=utcnow(),
    )


def publish_order_created_event(session: Session, order: Order) -> EventEnvelope:
    """Publish an order.created event for authorized location staff.

    Args:
        session: SQLAlchemy session for event storage
        order: The newly created Order object

    Returns:
        EventEnvelope with the published event details

    Raises:
        ValueError: If order is invalid or missing required fields
    """
    if order.id is None or not order.id.strip():
        raise ValueError("Order must have a valid ID to publish created events.")
    if order.location_id is None or not order.location_id.strip():
        raise ValueError("Order must have a location ID to publish created events.")

    data = {
        "fulfillmentMethod": order.fulfillment_method,
    }
    if order.confirmed_fulfillment_at is not None:
        data["dueTime"] = utc_isoformat(order.confirmed_fulfillment_at)
    elif order.requested_fulfillment_at is not None:
        data["dueTime"] = utc_isoformat(order.requested_fulfillment_at)

    return DEFAULT_EVENT_STORE.append(
        session,
        "order.created",
        "order",
        order.id,
        location_id=order.location_id,
        data=data,
        occurred_at=order.created_at,
    )


def publish_order_payment_changed_event(session: Session, order: Order) -> EventEnvelope:
    """Publish an order.payment_changed event after payment status update.

    Args:
        session: SQLAlchemy session for event storage
        order: The Order object with updated payment

    Returns:
        EventEnvelope with the published event details

    Raises:
        ValueError: If order is invalid or missing required fields
    """
    if order.id is None or not order.id.strip():
        raise ValueError("Order must have a valid ID to publish payment-changed events.")
    if order.location_id is None or not order.location_id.strip():
        raise ValueError("Order must have a location ID to publish payment-changed events.")

    if not order.payments:
        raise ValueError("Order must have a payment record to publish payment-changed events.")

    payment = order.payments[0]  # Most recent payment
    data = {
        "paymentStatus": payment.status,
    }

    return DEFAULT_EVENT_STORE.append(
        session,
        "order.payment_changed",
        "order",
        order.id,
        location_id=order.location_id,
        data=data,
        occurred_at=utcnow(),
    )


def publish_location_availability_changed_event(
    session: Session, location: Location
) -> EventEnvelope:
    """Publish a location.availability_changed event after service availability/modes update.

    Args:
        session: SQLAlchemy session for event storage
        location: The Location object with updated availability

    Returns:
        EventEnvelope with the published event details

    Raises:
        ValueError: If location is invalid or missing required fields
    """
    if location.id is None or not location.id.strip():
        raise ValueError("Location must have a valid ID to publish availability-changed events.")

    data = {
        "serviceAvailability": location.service_availability,
        "serviceModes": location.service_modes,
        "updatedAt": utc_isoformat(utcnow()),
    }

    return DEFAULT_EVENT_STORE.append(
        session,
        "location.availability_changed",
        "location",
        location.id,
        location_id=location.id,
        data=data,
        occurred_at=utcnow(),
    )


def publish_location_position_changed_event(
    session: Session, location: Location
) -> EventEnvelope:
    """Publish a location.position_changed event after truck coordinates update.

    Args:
        session: SQLAlchemy session for event storage
        location: The Location (food_truck) object with updated coordinates

    Returns:
        EventEnvelope with the published event details

    Raises:
        ValueError: If location is invalid or missing required fields
    """
    if location.id is None or not location.id.strip():
        raise ValueError("Location must have a valid ID to publish position-changed events.")
    if location.type != "food_truck":
        raise ValueError("Location must be a food_truck type to publish position-changed events.")
    if location.latitude is None or location.longitude is None:
        raise ValueError(
            "Truck location must have valid latitude/longitude to publish position-changed events."
        )

    now = utcnow()
    data = {
        "coordinates": {
            "latitude": location.latitude,
            "longitude": location.longitude,
        },
        "updatedAt": utc_isoformat(location.location_updated_at or now),
        "stale": (
            (now - ensure_utc(location.location_updated_at)).total_seconds() > 900
            if location.location_updated_at is not None
            else False
        ),
    }

    return DEFAULT_EVENT_STORE.append(
        session,
        "location.position_changed",
        "location",
        location.id,
        location_id=location.id,
        data=data,
        occurred_at=location.location_updated_at or now,
    )


@event.listens_for(Session, "before_flush")
def _publish_order_status_changes(
    session: Session, flush_context: object, instances: object
) -> None:
    """Auto-publish order.status_changed events for updated Order records.

    This SQLAlchemy event listener intercepts Order objects during flush
    to detect status changes and automatically publish corresponding events.
    """
    for status_update in session.new.union(session.dirty):
        if not isinstance(status_update, OrderStatusUpdate):
            continue

        if not inspect(status_update).pending:
            continue
        order = status_update.order
        if order is None and status_update.order_id is not None:
            order = session.get(Order, status_update.order_id)
        if order is None:
            continue
        # Payment flows publish separately for history entries appended to the order.
        if status_update.order_id is not None:
            publish_order_status_changed_event(session, order, status_update.previous_status)
        if status_update.customer_visible:
            enqueue_order_notifications(session, order, status_update.new_status)


__all__ = [
    "publish_location_availability_changed_event",
    "publish_location_position_changed_event",
    "publish_order_created_event",
    "publish_order_payment_changed_event",
    "publish_order_status_changed_event",
]
