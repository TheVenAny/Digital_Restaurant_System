"""Per-meal preparation tracking for every customer order.

Every meal purchase moves through the same four kitchen steps —
"Gathering ingredients", "Preparing meal", "Finishing up", and
"Packaging meal" — and each meal has its own estimated duration for
each step, derived deterministically from the menu item so the same
meal always carries the same unique timings.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utc_isoformat, utcnow
from app.domain.orders.models import MEAL_PREP_STEPS, MealPrepStep, Order, OrderItem

# Inclusive (minimum, maximum) minute ranges used to derive each meal's
# unique per-step estimate from its menu item identifier.
_STEP_MINUTE_RANGES: tuple[tuple[int, int], ...] = (
    (2, 6),   # Gathering ingredients
    (6, 18),  # Preparing meal
    (2, 8),   # Finishing up
    (1, 5),   # Packaging meal
)

_COMPLETED_ORDER_STATUSES = frozenset(
    {"ready_for_pickup", "out_for_delivery", "fulfilled"}
)
_IN_PROGRESS_ORDER_STATUSES = frozenset({"accepted", "preparing"})


def step_durations_for_menu_item(menu_item_id: str) -> tuple[int, ...]:
    """Return the estimated minutes for each prep step of one meal.

    The durations are derived from a stable hash of the menu item id, so
    each meal gets its own distinct, repeatable step timings.
    """
    digest = hashlib.sha256(menu_item_id.encode("utf-8")).digest()
    durations: list[int] = []
    for index, (minimum, maximum) in enumerate(_STEP_MINUTE_RANGES):
        span = maximum - minimum + 1
        durations.append(minimum + digest[index] % span)
    return tuple(durations)


def total_prep_minutes_for_menu_item(menu_item_id: str) -> int:
    """Total estimated preparation minutes for one meal."""
    return sum(step_durations_for_menu_item(menu_item_id))


def start_meal_prep_tracking(
    db: Session,
    order: Order,
    *,
    started_at: datetime | None = None,
) -> list[MealPrepStep]:
    """Create the prep-step schedule for every meal on an accepted order.

    Idempotent: items that already have prep steps are left untouched.
    Also records the order-level preparation estimate when absent.
    """
    start = ensure_utc(started_at or utcnow())
    created: list[MealPrepStep] = []
    longest_total_minutes = 0
    for item in order.items:
        durations = step_durations_for_menu_item(item.menu_item_id)
        longest_total_minutes = max(longest_total_minutes, sum(durations))
        if item.prep_steps:
            continue
        step_start = start
        for sequence, (step_name, minutes) in enumerate(zip(MEAL_PREP_STEPS, durations)):
            step_end = step_start + timedelta(minutes=minutes)
            step = MealPrepStep(
                order_item_id=item.id,
                order_item=item,
                step_name=step_name,
                sequence=sequence,
                estimated_minutes=minutes,
                started_at=step_start,
                estimated_completion_at=step_end,
            )
            db.add(step)
            created.append(step)
            step_start = step_end

    if order.estimate_minutes is None and longest_total_minutes > 0:
        order.estimate_minutes = longest_total_minutes
    if order.confirmed_fulfillment_at is None and longest_total_minutes > 0:
        order.confirmed_fulfillment_at = start + timedelta(minutes=longest_total_minutes)
    return created


def _step_status(step: MealPrepStep, *, order_status: str, at: datetime) -> str:
    if order_status in _COMPLETED_ORDER_STATUSES:
        return "completed"
    if order_status not in _IN_PROGRESS_ORDER_STATUSES:
        return "pending"
    if at >= ensure_utc(step.estimated_completion_at):
        return "completed"
    if at >= ensure_utc(step.started_at):
        return "in_progress"
    return "pending"


def _item_status(step_statuses: list[str]) -> str:
    if step_statuses and all(status == "completed" for status in step_statuses):
        return "completed"
    if any(status in {"in_progress", "completed"} for status in step_statuses):
        return "in_progress"
    return "pending"


def serialize_meal_prep(item: OrderItem, *, order_status: str, at: datetime | None = None) -> dict[str, Any]:
    """Serialize one meal's prep progress for the customer tracker."""
    now = ensure_utc(at or utcnow())
    steps: list[dict[str, Any]] = []
    statuses: list[str] = []
    for step in sorted(item.prep_steps, key=lambda value: value.sequence):
        status = _step_status(step, order_status=order_status, at=now)
        statuses.append(status)
        steps.append(
            {
                "step": step.step_name,
                "sequence": step.sequence,
                "estimatedMinutes": step.estimated_minutes,
                "startedAt": utc_isoformat(step.started_at),
                "estimatedCompletionAt": utc_isoformat(step.estimated_completion_at),
                "status": status,
            }
        )
    return {
        "prepStatus": _item_status(statuses) if steps else "pending",
        "prepSteps": steps,
    }


__all__ = [
    "MEAL_PREP_STEPS",
    "serialize_meal_prep",
    "start_meal_prep_tracking",
    "step_durations_for_menu_item",
    "total_prep_minutes_for_menu_item",
]
