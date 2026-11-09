"""Tests for ingredient-based menu availability and order consumption."""

from datetime import datetime
from typing import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.domain.inventory import Ingredient, InventoryBalance, InventoryMovement
from app.domain.menu import MenuIngredient, MenuItem, MenuItemLocation
from app.domain.locations import Location
from app.domain.orders.models import Order, OrderItem, Payment
from app.services.inventory import consume_ingredients_for_order
from app.services.orders import CheckoutValidationError, validate_checkout


@pytest.fixture
def database() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield test_sessions
    finally:
        engine.dispose()


@pytest.fixture
def db(database: sessionmaker[Session]) -> Iterator[Session]:
    session = database()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_menu_item_unavailable_when_ingredient_stock_insufficient(db: Session) -> None:
    """A menu item is unavailable at a location when its ingredient stock is too low."""
    from app.domain.menu import check_menu_item_available_at_location

    location = Location(
        id="loc_test1",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(location)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    mil = MenuItemLocation(
        location_id="loc_test1",
        menu_item_id="item_bread",
        available=True,
    )
    db.add(mil)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient)

    balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test1",
        quantity=1,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(balance)
    db.commit()

    assert not check_menu_item_available_at_location(db, "item_bread", "loc_test1")


def test_menu_item_available_when_ingredient_stock_sufficient(db: Session) -> None:
    """A menu item is available at a location when ingredient stock is sufficient."""
    from app.domain.menu import check_menu_item_available_at_location

    location = Location(
        id="loc_test2",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(location)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    mil = MenuItemLocation(
        location_id="loc_test2",
        menu_item_id="item_bread",
        available=True,
    )
    db.add(mil)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient)

    balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test2",
        quantity=10,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(balance)
    db.commit()

    assert check_menu_item_available_at_location(db, "item_bread", "loc_test2")


def test_checkout_rejects_unavailable_menu_item_due_to_insufficient_stock(db: Session) -> None:
    """Checkout validation rejects items unavailable due to insufficient ingredient stock."""
    from app.domain.menu import check_menu_item_available_at_location

    location = Location(
        id="loc_test3",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
        service_availability="open",
    )
    db.add(location)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    mil = MenuItemLocation(
        location_id="loc_test3",
        menu_item_id="item_bread",
        available=True,
        price_minor=500,
        currency="USD",
    )
    db.add(mil)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient)

    balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test3",
        quantity=1,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(balance)
    db.commit()

    assert not check_menu_item_available_at_location(db, "item_bread", "loc_test3")


def test_consume_ingredients_for_order_records_movements(db: Session) -> None:
    """Consuming ingredients for an order records inventory movements."""
    location = Location(
        id="loc_test4",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(location)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient)

    balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test4",
        quantity=10,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(balance)
    db.commit()

    movements = consume_ingredients_for_order(
        db,
        [("item_bread", 2)],
        "loc_test4",
        "ord_test",
    )

    assert len(movements) == 1
    movement = movements[0]
    assert movement.ingredient_id == "ing_flour"
    assert movement.location_id == "loc_test4"
    assert movement.quantity_delta == -4
    assert movement.reason == "order_use"
    assert movement.order_id == "ord_test"

    from sqlalchemy import select
    final_balance = db.scalar(
        select(InventoryBalance).where(
            InventoryBalance.ingredient_id == "ing_flour",
            InventoryBalance.location_id == "loc_test4"
        )
    )
    assert final_balance.quantity == 6


def test_consume_ingredients_for_order_rejects_insufficient_stock(db: Session) -> None:
    """Consuming ingredients fails if stock is insufficient."""
    location = Location(
        id="loc_test5",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(location)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=5,
    )
    db.add(menu_ingredient)

    balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test5",
        quantity=8,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(balance)
    db.commit()

    with pytest.raises(ValueError) as exc_info:
        consume_ingredients_for_order(
            db,
            [("item_bread", 2)],
            "loc_test5",
            "ord_test",
        )
    assert "insufficient stock" in str(exc_info.value).lower()


def test_consume_ingredients_for_multiple_items(db: Session) -> None:
    """Consuming ingredients for multiple distinct menu items."""
    location = Location(
        id="loc_test6",
        name="Test Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(location)

    flour = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(flour)

    yeast = Ingredient(
        id="ing_yeast",
        name="Yeast",
        unit_of_measure="g",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(yeast)

    bread = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(bread)

    pastry = MenuItem(
        id="item_pastry",
        name="Pastry",
        description="Flaky pastry",
        price_minor=300,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(pastry)

    menu_ingredient_bread_flour = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient_bread_flour)

    menu_ingredient_bread_yeast = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_yeast",
        quantity=5,
    )
    db.add(menu_ingredient_bread_yeast)

    menu_ingredient_pastry_flour = MenuIngredient(
        menu_item_id="item_pastry",
        ingredient_id="ing_flour",
        quantity=1,
    )
    db.add(menu_ingredient_pastry_flour)

    flour_balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_test6",
        quantity=100,
        low_stock_threshold=10,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(flour_balance)

    yeast_balance = InventoryBalance(
        ingredient_id="ing_yeast",
        location_id="loc_test6",
        quantity=100,
        low_stock_threshold=10,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(yeast_balance)
    db.commit()

    movements = consume_ingredients_for_order(
        db,
        [("item_bread", 1), ("item_pastry", 2)],
        "loc_test6",
        "ord_test",
    )

    assert len(movements) == 3

    flour_movements = [m for m in movements if m.ingredient_id == "ing_flour"]
    yeast_movements = [m for m in movements if m.ingredient_id == "ing_yeast"]

    assert len(flour_movements) == 2
    flour_delta_total = sum(m.quantity_delta for m in flour_movements)
    assert flour_delta_total == -4

    assert len(yeast_movements) == 1
    assert yeast_movements[0].quantity_delta == -5

    from sqlalchemy import select
    final_flour_balance = db.scalar(
        select(InventoryBalance).where(InventoryBalance.ingredient_id == "ing_flour", InventoryBalance.location_id == "loc_test6")
    )
    final_yeast_balance = db.scalar(
        select(InventoryBalance).where(InventoryBalance.ingredient_id == "ing_yeast", InventoryBalance.location_id == "loc_test6")
    )
    assert final_flour_balance.quantity == 96
    assert final_yeast_balance.quantity == 95


def test_ingredient_stock_is_location_scoped(db: Session) -> None:
    """Ingredient stock at one location does not affect another location's availability."""
    from app.domain.menu import check_menu_item_available_at_location

    restaurant = Location(
        id="loc_restaurant",
        name="Restaurant",
        type="restaurant",
        timezone="America/New_York",
    )
    db.add(restaurant)

    truck = Location(
        id="loc_truck",
        name="Food Truck",
        type="food_truck",
        timezone="America/New_York",
    )
    db.add(truck)

    ingredient = Ingredient(
        id="ing_flour",
        name="Flour",
        unit_of_measure="kg",
        active=True,
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(ingredient)

    menu_item = MenuItem(
        id="item_bread",
        name="Bread",
        description="Fresh bread",
        price_minor=500,
        currency="USD",
        options=[],
        dietary_attributes=[],
        active=True,
    )
    db.add(menu_item)

    for location_id in ["loc_restaurant", "loc_truck"]:
        mil = MenuItemLocation(
            location_id=location_id,
            menu_item_id="item_bread",
            available=True,
        )
        db.add(mil)

    menu_ingredient = MenuIngredient(
        menu_item_id="item_bread",
        ingredient_id="ing_flour",
        quantity=2,
    )
    db.add(menu_ingredient)

    restaurant_balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_restaurant",
        quantity=10,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(restaurant_balance)

    truck_balance = InventoryBalance(
        ingredient_id="ing_flour",
        location_id="loc_truck",
        quantity=1,
        low_stock_threshold=5,
        updated_at="2026-01-01T00:00:00Z",
    )
    db.add(truck_balance)
    db.commit()

    assert check_menu_item_available_at_location(db, "item_bread", "loc_restaurant")
    assert not check_menu_item_available_at_location(db, "item_bread", "loc_truck")
