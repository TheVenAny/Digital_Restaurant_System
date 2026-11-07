from __future__ import annotations

from datetime import datetime
from typing import Callable, Iterable

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utcnow
from app.domain.orders.models import Order


def find_due_orders(
    db: Session,
    *,
    now: datetime | None = None,
    include_statuses: Iterable[str] = ("accepted", "preparing"),
) -> list[Order]:
    threshold = ensure_utc(now or utcnow())
    status_list = tuple(include_statuses)
    stmt = select(Order).where(Order.status.in_(status_list)).where(
        or_(
            Order.confirmed_fulfillment_at.is_not(None),
            Order.requested_fulfillment_at.is_not(None),
        )
    )
    stmt = stmt.where(
        or_(
            Order.confirmed_fulfillment_at <= threshold,
            Order.requested_fulfillment_at <= threshold,
        )
    )
    return list(db.execute(stmt).scalars().all())


def process_due_order_jobs(
    db: Session,
    *,
    now: datetime | None = None,
    notification_callback: Callable[[Order], object] | None = None,
) -> list[str]:
    """Advance accepted or preparing orders whose scheduled time is due."""

    threshold = ensure_utc(now or utcnow())
    due_orders = find_due_orders(db, now=threshold)
    processed: list[str] = []
    for order in due_orders:
        if order.status == "accepted":
            order.status = "preparing"
            order.updated_at = threshold
        if notification_callback is not None:
            notification_callback(order)
        processed.append(order.id)

    if processed:
        db.flush()
    return processed


__all__ = ["find_due_orders", "process_due_order_jobs"]
