from __future__ import annotations

from datetime import datetime
from typing import Callable, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utcnow
from app.domain.orders.models import Order, OrderStatusUpdate
# Register the listener that publishes persisted order status changes.
from app.services import operational_events  # noqa: F401
from app.services.meal_tracking import start_meal_prep_tracking


def find_due_orders(
    db: Session,
    *,
    now: datetime | None = None,
    include_statuses: Iterable[str] = ("accepted", "preparing"),
    lock: bool = False,
) -> list[Order]:
    threshold = ensure_utc(now or utcnow())
    stmt = (
        select(Order)
        .where(
            Order.status.in_(tuple(include_statuses)),
            Order.requested_fulfillment_at <= threshold,
        )
        .order_by(Order.requested_fulfillment_at, Order.id)
    )
    if lock:
        stmt = stmt.with_for_update(skip_locked=True)
    return list(db.scalars(stmt))


def process_due_order_jobs(
    db: Session,
    *,
    now: datetime | None = None,
    notification_callback: Callable[[Order], object] | None = None,
) -> list[str]:
    """Advance due scheduled orders within the caller's transaction."""

    threshold = ensure_utc(now or utcnow())
    due_orders = find_due_orders(db, now=threshold, include_statuses=("accepted",), lock=True)
    processed: list[str] = []
    for order in due_orders:
        order.status = "preparing"
        order.updated_at = threshold
        start_meal_prep_tracking(db, order, started_at=threshold)
        # The operational event listener writes the tracker event to the outbox.
        db.add(
            OrderStatusUpdate(
                order_id=order.id,
                previous_status="accepted",
                new_status="preparing",
                actor="worker:scheduled-orders",
                created_at=threshold,
            )
        )
        if notification_callback is not None:
            notification_callback(order)
        processed.append(order.id)

    if processed:
        db.flush()
    return processed


__all__ = ["find_due_orders", "process_due_order_jobs"]
