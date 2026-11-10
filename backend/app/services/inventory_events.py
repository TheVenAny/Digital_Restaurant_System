from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utcnow
from app.events.outbox import DEFAULT_EVENT_STORE, EventEnvelope


def publish_low_stock_event(
    session: Session,
    ingredient_id: str,
    location_id: str,
    current_quantity: int,
    low_stock_threshold: int,
    occurred_at: datetime | None = None,
) -> EventEnvelope:
    """
    Publish a low-stock event for an ingredient at a location.

    The event is recorded in the outbox for transactional consistency
    and will be relayed to authorized managers at that location.

    Args:
        session: SQLAlchemy session within a transaction
        ingredient_id: The ingredient ID
        location_id: The location ID
        current_quantity: Current stock quantity
        low_stock_threshold: The configured low-stock threshold
        occurred_at: When the low-stock condition was detected (defaults to now)

    Returns:
        EventEnvelope for the published event
    """
    return DEFAULT_EVENT_STORE.append(
        session,
        "inventory.low_stock",
        "ingredient",
        ingredient_id,
        location_id=location_id,
        data={
            "locationId": location_id,
            "ingredientId": ingredient_id,
            "remainingQuantity": current_quantity,
            "threshold": low_stock_threshold,
        },
        occurred_at=ensure_utc(occurred_at) if occurred_at else utcnow(),
    )


def publish_menu_availability_changed_event(
    session: Session,
    menu_item_id: str,
    location_id: str,
    now_available: bool,
    reason: str | None = None,
    occurred_at: datetime | None = None,
) -> EventEnvelope:
    """
    Publish a menu-availability-changed event when a menu item's availability changes.

    The event is recorded in the outbox for transactional consistency and will be
    relayed to customers viewing that location's menu and authorized staff.

    Args:
        session: SQLAlchemy session within a transaction
        menu_item_id: The menu item ID
        location_id: The location ID
        now_available: True if the item became available, False if it became unavailable
        reason: Optional human-readable reason (e.g., "insufficient_stock", "manual_change")
        occurred_at: When the availability change occurred (defaults to now)

    Returns:
        EventEnvelope for the published event
    """
    return DEFAULT_EVENT_STORE.append(
        session,
        "location.availability_changed",
        "location",
        location_id,
        location_id=location_id,
        data={
            "locationId": location_id,
            "changedItemId": menu_item_id,
            "available": now_available,
            "reason": reason or "stock_updated",
        },
        occurred_at=ensure_utc(occurred_at) if occurred_at else utcnow(),
    )


def check_and_publish_menu_availability_changes(
    session: Session,
    location_id: str,
    ingredient_id: str,
    new_quantity: int,
) -> None:
    """
    Check if any menu items at this location became unavailable due to
    insufficient ingredient stock, and publish availability-changed events.

    This should be called after ingredient stock changes to notify customers
    of menu item unavailability due to stock shortage.

    Args:
        session: SQLAlchemy session within a transaction
        location_id: The location where stock changed
        ingredient_id: The ingredient that was consumed
        new_quantity: The new quantity after consumption
    """
    from app.domain.menu import MenuIngredient, MenuItemLocation
    from sqlalchemy import and_, select

    # Find all menu items that use this ingredient
    stmt = select(MenuIngredient).where(MenuIngredient.ingredient_id == ingredient_id)
    menu_ingredients = session.execute(stmt).scalars().all()

    for menu_ingredient in menu_ingredients:
        menu_item_id = menu_ingredient.menu_item_id

        # Check if this menu item is available at this location
        mil = session.scalar(
            select(MenuItemLocation).where(
                and_(
                    MenuItemLocation.menu_item_id == menu_item_id,
                    MenuItemLocation.location_id == location_id,
                )
            )
        )

        if mil is None or not mil.available:
            continue

        # Check current availability based on all ingredients
        from app.domain.menu import check_menu_item_available_at_location

        is_available = check_menu_item_available_at_location(session, menu_item_id, location_id)

        # If it was available but is now unavailable, publish event
        if not is_available:
            publish_menu_availability_changed_event(
                session,
                menu_item_id,
                location_id,
                False,
                reason="insufficient_stock",
            )


__all__ = [
    "publish_low_stock_event",
    "publish_menu_availability_changed_event",
    "check_and_publish_menu_availability_changes",
]
