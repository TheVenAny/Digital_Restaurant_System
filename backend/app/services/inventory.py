from __future__ import annotations

from sqlalchemy.orm import Session

from app.auth import AuthIdentity, AuthorizationBackend, authorize_location
from app.domain.inventory import InventoryMovement, InventoryMovementReason
from app.domain.inventory.models import _record_movement


async def record_authorized_adjustment(
    db: Session,
    identity: AuthIdentity,
    authorization_backend: AuthorizationBackend,
    ingredient_id: str,
    location_id: str,
    quantity_delta: int,
    notes: str | None = None,
    reason: InventoryMovementReason | str = InventoryMovementReason.ADJUSTMENT,
) -> InventoryMovement:
    """Record an adjustment only after checking the actor's current location grant."""
    await authorize_location(
        identity,
        location_id,
        "inventory.manage",
        authorization_backend,
    )
    normalized_reason = InventoryMovementReason(reason)
    return _record_movement(
        db,
        ingredient_id,
        location_id,
        quantity_delta,
        normalized_reason,
        actor_id=identity.subject,
        notes=notes,
        allow_negative_adjustment=normalized_reason == InventoryMovementReason.ADJUSTMENT,
    )


def consume_ingredients_for_order(
    db: Session,
    menu_items_with_quantities: list[tuple[str, int]],
    location_id: str,
    order_id: str,
) -> list[InventoryMovement]:
    """
    Consume ingredients for an order based on menu items and their quantities.
    
    This function must be called within a transaction so that ingredient consumption
    is atomic with order creation. If any ingredient has insufficient stock,
    a ValueError is raised and the transaction is rolled back.
    
    Args:
        db: SQLAlchemy session within a transaction
        menu_items_with_quantities: List of (menu_item_id, quantity) tuples
        location_id: Location where the order is being placed
        order_id: Order ID to associate with movements
        
    Returns:
        List of InventoryMovement records created
        
    Raises:
        ValueError: If insufficient stock for any ingredient
    """
    from app.domain.menu import get_menu_ingredients
    from app.domain.inventory import get_inventory_balance

    movements: list[InventoryMovement] = []
    
    for menu_item_id, order_quantity in menu_items_with_quantities:
        menu_ingredients = get_menu_ingredients(db, menu_item_id)
        
        for menu_ingredient, _ingredient in menu_ingredients:
            ingredient_id = menu_ingredient.ingredient_id
            quantity_needed = menu_ingredient.quantity * order_quantity
            
            balance = get_inventory_balance(db, ingredient_id, location_id)
            current_quantity = balance.quantity if balance is not None else 0
            
            if current_quantity < quantity_needed:
                raise ValueError(
                    f"Insufficient stock for ingredient {ingredient_id!r} "
                    f"at location {location_id!r}: "
                    f"need {quantity_needed}, have {current_quantity}"
                )
    
    for menu_item_id, order_quantity in menu_items_with_quantities:
        menu_ingredients = get_menu_ingredients(db, menu_item_id)
        
        for menu_ingredient, _ingredient in menu_ingredients:
            ingredient_id = menu_ingredient.ingredient_id
            quantity_delta = -(menu_ingredient.quantity * order_quantity)
            
            movement = _record_movement(
                db,
                ingredient_id,
                location_id,
                quantity_delta,
                InventoryMovementReason.ORDER_USE,
                order_id=order_id,
            )
            movements.append(movement)
    
    return movements


__all__ = ["record_authorized_adjustment", "consume_ingredients_for_order"]

