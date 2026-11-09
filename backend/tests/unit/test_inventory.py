from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import AuthIdentity, LocationGrant
from app.db.base import Base
from app.domain.inventory import (
    Ingredient,
    InventoryBalance,
    InventoryMovement,
    InventoryMovementReason,
    get_inventory_balance,
    record_movement,
)
from app.domain.locations import Location
from app.domain.orders import models as _order_models
from app.services.inventory import record_authorized_adjustment

_ = _order_models


class _MemoryAuthorizationBackend:
    def __init__(self, grant: LocationGrant | None) -> None:
        self.grant = grant

    async def get_location_grant(
        self, subject: str, location_id: str
    ) -> LocationGrant | None:
        return self.grant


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
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def inventory_records(database: sessionmaker[Session]) -> tuple[str, str]:
    with database() as db:
        db.add_all(
            [
                Ingredient(
                    id="ingredient-tomatoes",
                    name="Tomatoes",
                    unit_of_measure="kg",
                    created_at="2026-11-09T12:00:00Z",
                    updated_at="2026-11-09T12:00:00Z",
                ),
                Location(
                    id="location-restaurant",
                    name="Restaurant",
                    type="restaurant",
                    service_availability="open",
                ),
            ]
        )
        db.commit()
    return "ingredient-tomatoes", "location-restaurant"


def test_movement_reasons_cover_supported_inventory_operations() -> None:
    assert {reason.value for reason in InventoryMovementReason} == {
        "receipt",
        "order_use",
        "adjustment",
        "waste",
    }


def test_receipt_and_order_use_are_persisted_transactionally(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        receipt = record_movement(
            db, ingredient_id, location_id, 100, InventoryMovementReason.RECEIPT
        )
        db.commit()

        consumption = record_movement(
            db,
            ingredient_id,
            location_id,
            -35,
            InventoryMovementReason.ORDER_USE,
            order_id="order-1",
        )
        db.commit()

        balance = get_inventory_balance(db, ingredient_id, location_id)
        assert balance is not None
        assert balance.quantity == 65
        assert receipt.id.startswith("inv_")
        assert consumption.order_id == "order-1"
        assert list(db.scalars(select(InventoryMovement))) == [receipt, consumption]


def test_insufficient_stock_rejection_leaves_no_partial_changes(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        with pytest.raises(ValueError, match="balance would be negative"):
            record_movement(
                db, ingredient_id, location_id, -1, InventoryMovementReason.ORDER_USE
            )

        assert get_inventory_balance(db, ingredient_id, location_id) is None
        assert list(db.scalars(select(InventoryMovement))) == []


def test_negative_adjustment_requires_explicit_authorization(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        record_movement(
            db, ingredient_id, location_id, 5, InventoryMovementReason.RECEIPT
        )
        db.commit()

        with pytest.raises(PermissionError, match="explicit inventory-management"):
            record_movement(
                db,
                ingredient_id,
                location_id,
                -10,
                InventoryMovementReason.ADJUSTMENT,
                actor_id="manager-1",
            )

        db.commit()
        balance = get_inventory_balance(db, ingredient_id, location_id)
        assert balance is not None
        assert balance.quantity == 5
        assert len(list(db.scalars(select(InventoryMovement)))) == 1


def test_authorized_negative_adjustment_persists(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        movement = asyncio.run(
            record_authorized_adjustment(
                db,
                AuthIdentity(subject="manager-1", claims={}),
                _MemoryAuthorizationBackend(
                    LocationGrant(
                        role="manager",
                        permissions=frozenset({"inventory.manage"}),
                    )
                ),
                ingredient_id,
                location_id,
                -5,
                notes="Authorized inventory correction",
            )
        )
        db.commit()

        balance = get_inventory_balance(db, ingredient_id, location_id)
        assert balance is not None
        assert balance.quantity == -5
        assert movement.actor_id == "manager-1"
        assert movement.reason == InventoryMovementReason.ADJUSTMENT.value


def test_adjustment_service_rejects_actor_without_location_permission(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        with pytest.raises(HTTPException) as error:
            asyncio.run(
                record_authorized_adjustment(
                    db,
                    AuthIdentity(subject="staff-1", claims={}),
                    _MemoryAuthorizationBackend(
                        LocationGrant(role="staff", permissions=frozenset())
                    ),
                    ingredient_id,
                    location_id,
                    -5,
                )
            )

        assert error.value.status_code == 403
        assert get_inventory_balance(db, ingredient_id, location_id) is None
        assert list(db.scalars(select(InventoryMovement))) == []


def test_unknown_movement_reason_is_rejected(
    database: sessionmaker[Session],
    inventory_records: tuple[str, str],
) -> None:
    ingredient_id, location_id = inventory_records
    with database() as db:
        with pytest.raises(ValueError, match="Invalid inventory movement reason"):
            record_movement(db, ingredient_id, location_id, 1, "transfer")

        assert get_inventory_balance(db, ingredient_id, location_id) is None


def test_inventory_balance_table_allows_authorized_negative_values() -> None:
    constraints = {
        constraint.name
        for constraint in InventoryBalance.__table__.constraints
        if constraint.name
    }
    assert "ck_inventory_balances_nonnegative" not in constraints
