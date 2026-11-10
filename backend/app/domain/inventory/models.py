from __future__ import annotations

from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.base import Base
from app.domain.common import generate_opaque_id, utc_isoformat, utcnow


class InventoryMovementReason(str, Enum):
    """Valid reasons for inventory movement."""

    RECEIPT = "receipt"
    ORDER_USE = "order_use"
    ADJUSTMENT = "adjustment"
    WASTE = "waste"


class Ingredient(Base):
    """An ingredient that may be consumed by menu items and tracked in inventory."""

    __tablename__ = "ingredients"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(50), nullable=False)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[str] = mapped_column(String(30), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(30), nullable=False)

    def __repr__(self) -> str:
        return f"Ingredient(id={self.id!r}, name={self.name!r}, unit={self.unit_of_measure!r})"


class InventoryBalance(Base):
    """Current quantity and low-stock threshold for an ingredient at a location."""

    __tablename__ = "inventory_balances"
    __table_args__ = (
        CheckConstraint("low_stock_threshold >= 0", name="ck_thresholds_nonnegative"),
    )

    ingredient_id: Mapped[str] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    location_id: Mapped[str] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), primary_key=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[str] = mapped_column(String(30), nullable=False)

    def __repr__(self) -> str:
        return (
            f"InventoryBalance(ingredient={self.ingredient_id!r}, "
            f"location={self.location_id!r}, quantity={self.quantity}, "
            f"threshold={self.low_stock_threshold})"
        )


class InventoryMovement(Base):
    """A transactional record of a stock change for an ingredient at a location."""

    __tablename__ = "inventory_movements"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    ingredient_id: Mapped[str] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False
    )
    location_id: Mapped[str] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), nullable=False
    )
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    order_id: Mapped[str | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL")
    )
    actor_id: Mapped[str | None] = mapped_column(String(128))
    notes: Mapped[str | None] = mapped_column(Text)
    timestamp: Mapped[str] = mapped_column(String(30), nullable=False)

    def __repr__(self) -> str:
        return (
            f"InventoryMovement(id={self.id!r}, ingredient={self.ingredient_id!r}, "
            f"location={self.location_id!r}, delta={self.quantity_delta}, reason={self.reason!r})"
        )


def get_inventory_balance(
    db: Session, ingredient_id: str, location_id: str
) -> InventoryBalance | None:
    """Retrieve current balance for an ingredient at a location."""
    statement = select(InventoryBalance).where(
        InventoryBalance.ingredient_id == ingredient_id,
        InventoryBalance.location_id == location_id,
    )
    return db.execute(statement).scalar_one_or_none()


def _record_movement(
    db: Session,
    ingredient_id: str,
    location_id: str,
    quantity_delta: int,
    reason: InventoryMovementReason | str,
    order_id: str | None = None,
    actor_id: str | None = None,
    notes: str | None = None,
    *,
    allow_negative_adjustment: bool = False,
    publish_events: bool = True,
) -> InventoryMovement:
    """
    Record an inventory movement and update the balance in the caller's transaction.

    The caller must authorize the actor for inventory management at this location
    before setting ``allow_negative_adjustment``. Only that explicit adjustment
    workflow may produce a negative balance.
    
    Args:
        db: SQLAlchemy session
        ingredient_id: The ingredient ID
        location_id: The location ID
        quantity_delta: The quantity change
        reason: The reason for the movement
        order_id: Optional order ID for ORDER_USE movements
        actor_id: Optional actor ID for adjustments
        notes: Optional notes
        allow_negative_adjustment: Whether to allow negative balance (admin adjustments only)
        publish_events: Whether to publish low-stock events (set to False for bulk operations)
    """
    try:
        reason_str = InventoryMovementReason(reason).value
    except ValueError as exc:
        raise ValueError(f"Invalid inventory movement reason: {reason!r}") from exc

    if allow_negative_adjustment and reason_str != InventoryMovementReason.ADJUSTMENT.value:
        raise ValueError("Negative-balance authorization is only valid for adjustments.")

    balance = get_inventory_balance(db, ingredient_id, location_id)
    current_quantity = balance.quantity if balance is not None else 0
    new_quantity = current_quantity + quantity_delta

    if new_quantity < 0 and not allow_negative_adjustment:
        if reason_str == InventoryMovementReason.ADJUSTMENT.value:
            raise PermissionError(
                "A negative adjustment requires explicit inventory-management authorization."
            )
        raise ValueError(
            f"Cannot record {reason_str} movement: balance would be negative "
            f"({new_quantity})."
        )

    if new_quantity < 0 and not actor_id:
        raise ValueError("An authorized negative adjustment must identify its actor.")

    from datetime import datetime as dt
    
    now_dt = utcnow()
    now = utc_isoformat()
    if balance is None:
        balance = InventoryBalance(
            ingredient_id=ingredient_id,
            location_id=location_id,
            quantity=new_quantity,
            low_stock_threshold=0,
            updated_at=now,
        )
        db.add(balance)
    else:
        balance.quantity = new_quantity
        balance.updated_at = now

    movement = InventoryMovement(
        id=generate_opaque_id("inv_"),
        ingredient_id=ingredient_id,
        location_id=location_id,
        quantity_delta=quantity_delta,
        reason=reason_str,
        order_id=order_id,
        actor_id=actor_id,
        notes=notes,
        timestamp=now,
    )
    db.add(movement)

    # Publish low-stock event if the balance fell below its threshold
    # Only publish if we crossed the threshold (were above, now below)
    if publish_events and new_quantity < balance.low_stock_threshold:
        # Only publish if we were previously above the threshold
        previous_quantity = current_quantity
        if previous_quantity >= balance.low_stock_threshold:
            from app.services.inventory_events import publish_low_stock_event

            publish_low_stock_event(
                db,
                ingredient_id,
                location_id,
                new_quantity,
                balance.low_stock_threshold,
                occurred_at=now_dt,
            )

    # Publish menu availability changes if stock decreased through normal operations
    # Skip for negative adjustments since those are admin corrections
    if publish_events and quantity_delta < 0 and reason_str != InventoryMovementReason.ADJUSTMENT.value:
        from app.services.inventory_events import check_and_publish_menu_availability_changes

        check_and_publish_menu_availability_changes(
            db, location_id, ingredient_id, new_quantity
        )

    return movement


def record_movement(
    db: Session,
    ingredient_id: str,
    location_id: str,
    quantity_delta: int,
    reason: InventoryMovementReason | str,
    order_id: str | None = None,
    actor_id: str | None = None,
    notes: str | None = None,
    *,
    publish_events: bool = True,
) -> InventoryMovement:
    """Record a movement without permitting a negative balance.
    
    Args:
        publish_events: Whether to publish low-stock events (set to False for bulk operations)
    """
    return _record_movement(
        db,
        ingredient_id,
        location_id,
        quantity_delta,
        reason,
        order_id,
        actor_id,
        notes,
        publish_events=publish_events,
    )


__all__ = [
    "Ingredient",
    "InventoryBalance",
    "InventoryMovement",
    "InventoryMovementReason",
    "get_inventory_balance",
    "record_movement",
]
