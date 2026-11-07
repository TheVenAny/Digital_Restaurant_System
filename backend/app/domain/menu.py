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


__all__ = ["MenuItem", "MenuItemLocation", "get_location_menu"]
