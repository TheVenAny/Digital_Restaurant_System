from __future__ import annotations

from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.base import Base


class MenuItem(Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("price_minor >= 0", name="ck_menu_items_price_nonnegative"),
        CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_menu_items_currency_format",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000))
    price_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    options: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    dietary_attributes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    nutrition: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    allergen_information: Mapped[str | None] = mapped_column(String(2000))
    active: Mapped[bool] = mapped_column(default=True, nullable=False)


class MenuItemLocation(Base):
    __tablename__ = "menu_item_locations"
    __table_args__ = (
        CheckConstraint(
            "(price_minor IS NULL AND currency IS NULL) OR "
            "(price_minor IS NOT NULL AND currency IS NOT NULL)",
            name="ck_menu_item_locations_price_override_pair",
        ),
        CheckConstraint(
            "price_minor IS NULL OR price_minor >= 0",
            name="ck_menu_item_locations_price_nonnegative",
        ),
        CheckConstraint(
            "currency IS NULL OR "
            "(length(currency) = 3 AND currency = upper(currency))",
            name="ck_menu_item_locations_currency_format",
        ),
    )

    location_id: Mapped[str] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), primary_key=True
    )
    menu_item_id: Mapped[str] = mapped_column(
        ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    available: Mapped[bool] = mapped_column(default=True, nullable=False)
    price_minor: Mapped[int | None] = mapped_column(Integer)
    currency: Mapped[str | None] = mapped_column(String(3))


class MenuIngredient(Base):
    """Defines the quantity of an ingredient consumed by a menu item."""

    __tablename__ = "menu_ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_menu_ingredients_quantity_positive"),
    )

    menu_item_id: Mapped[str] = mapped_column(
        ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[str] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return (
            f"MenuIngredient(menu_item={self.menu_item_id!r}, "
            f"ingredient={self.ingredient_id!r}, quantity={self.quantity})"
        )


def get_location_menu(db: Session, location_id: str) -> list[tuple[MenuItem, MenuItemLocation]]:
    statement = (
        select(MenuItem, MenuItemLocation)
        .join(MenuItemLocation, MenuItemLocation.menu_item_id == MenuItem.id)
        .where(
            MenuItemLocation.location_id == location_id,
            MenuItem.active.is_(True),
        )
        .order_by(MenuItem.name, MenuItem.id)
    )
    return list(db.execute(statement).all())


def get_menu_ingredients(db: Session, menu_item_id: str) -> list[tuple[MenuIngredient, Any]]:
    """Fetch all ingredients consumed by a menu item, with their details."""
    from app.domain.inventory import Ingredient

    statement = (
        select(MenuIngredient, Ingredient)
        .join(Ingredient, Ingredient.id == MenuIngredient.ingredient_id)
        .where(MenuIngredient.menu_item_id == menu_item_id)
        .order_by(MenuIngredient.ingredient_id)
    )
    return list(db.execute(statement).all())


def check_menu_item_available_at_location(
    db: Session, menu_item_id: str, location_id: str
) -> bool:
    """
    Check if a menu item is available at a location, considering both
    menu_item_locations record and ingredient availability.
    """
    from app.domain.inventory import get_inventory_balance

    mil = db.scalar(
        select(MenuItemLocation).where(
            MenuItemLocation.menu_item_id == menu_item_id,
            MenuItemLocation.location_id == location_id,
        )
    )
    if mil is None or not mil.available:
        return False

    menu_ingredients = get_menu_ingredients(db, menu_item_id)
    for menu_ingredient, _ingredient in menu_ingredients:
        balance = get_inventory_balance(db, menu_ingredient.ingredient_id, location_id)
        if balance is None or balance.quantity < menu_ingredient.quantity:
            return False

    return True


def menu_option_choices(group: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"id": choice, "name": choice} if isinstance(choice, str) else choice
        for choice in group.get("selections", group.get("choices", []))
    ]


def menu_option_limits(group: dict[str, Any]) -> tuple[int, int]:
    minimum = max(
        int(group.get("minSelections", group.get("min", 0))),
        int(bool(group.get("required"))),
    )
    maximum = int(group.get("maxSelections", group.get("max", 1)))
    return minimum, maximum


def menu_option_price_delta(choice: dict[str, Any]) -> int:
    return int(choice.get("price_delta_minor", (choice.get("priceAdjustment") or {}).get("amountMinor", 0)))


__all__ = ["MenuItem", "MenuItemLocation", "MenuIngredient", "get_location_menu", "get_menu_ingredients", "check_menu_item_available_at_location"]
