from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.domain.customers import Customer
from app.domain.inventory.models import Ingredient, InventoryBalance
from app.domain.locations import Location
from app.domain.menu import MenuItemLocation
from app.domain.orders import models as _order_models
from app.domain.staff import StaffAccount, StaffLocation, staff_has_permission
from app.seed_data import seed_database

_ = _order_models


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        yield session
    Base.metadata.drop_all(engine)


def test_acceptance_seed_has_three_isolated_locations(db: Session) -> None:
    seed_database(db)

    locations = list(db.scalars(select(Location).order_by(Location.id)))
    assert [(location.id, location.type) for location in locations] == [
        ("downtown-restaurant", "restaurant"),
        ("main-truck", "food_truck"),
        ("riverfront-truck", "food_truck"),
    ]

    links = {
        (link.location_id, link.menu_item_id): link.available
        for link in db.scalars(select(MenuItemLocation))
    }
    assert links[("downtown-restaurant", "salad-01")] is True
    assert links[("main-truck", "salad-01")] is False
    assert links[("riverfront-truck", "pizza-01")] is True
    assert links[("riverfront-truck", "salad-01")] is False

    ingredients = list(db.scalars(select(Ingredient)))
    balances = list(db.scalars(select(InventoryBalance)))
    assert len(balances) == len(ingredients) * len(locations)

    mixed_greens = {
        balance.location_id: balance
        for balance in balances
        if balance.ingredient_id == "mixed-greens"
    }
    assert mixed_greens["riverfront-truck"].quantity == 50
    assert mixed_greens["riverfront-truck"].quantity < 100
    assert mixed_greens["downtown-restaurant"].quantity == 10000
    assert mixed_greens["main-truck"].quantity == 10000

    manager = db.get(StaffAccount, "acceptance-manager")
    assert manager is not None
    grants = list(
        db.scalars(
            select(StaffLocation)
            .where(StaffLocation.staff_account_id == manager.id)
            .order_by(StaffLocation.location_id)
        )
    )
    assert [grant.location_id for grant in grants] == [
        "downtown-restaurant",
        "main-truck",
        "riverfront-truck",
    ]
    for location in locations:
        for permission in (
            "inventory.manage",
            "location.manage",
            "menu.manage",
            "staff.manage",
        ):
            assert staff_has_permission(db, manager.id, permission, location_id=location.id)

    customer = db.get(Customer, "acceptance-customer")
    assert customer is not None
    assert customer.email == "acceptance-customer@local.test"
