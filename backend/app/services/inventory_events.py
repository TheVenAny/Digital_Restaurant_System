from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.common import generate_opaque_id, utc_isoformat


def publish_low_stock_event(
    db: Session,
    ingredient_id: str,
    location_id: str,
    current_quantity: int,
    low_stock_threshold: int,
) -> None:
    """
    Publish a low-stock event for an ingredient at a location.
    
    The event is recorded in the outbox for transactional consistency
    and will be relayed to authorized managers at that location.
    """
    from app.events.models import OutboxEvent

    event_id = generate_opaque_id("evt_")
    now = utc_isoformat()
    
    event_data = {
        "event_type": "inventory.low_stock",
        "ingredient_id": ingredient_id,
        "location_id": location_id,
        "current_quantity": current_quantity,
        "low_stock_threshold": low_stock_threshold,
        "timestamp": now,
    }

    outbox_event = OutboxEvent(
        id=event_id,
        aggregate_id=location_id,
        aggregate_type="location",
        event_type="inventory.low_stock",
        event_data=event_data,
        created_at=now,
        published_at=None,
    )
    
    db.add(outbox_event)


__all__ = ["publish_low_stock_event"]
