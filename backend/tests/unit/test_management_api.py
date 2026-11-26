from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.base import Base
from app.db.session import get_db
from app.domain.common import utcnow
from app.domain.inventory import Ingredient, InventoryBalance
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation
from app.domain.staff import Role, StaffAccount, StaffLocation
from app.main import create_app
from app.services.fulfillment import FulfillmentValidationError, validate_fulfillment


@pytest.fixture
def manager_api() -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_db():
        with test_sessions() as session:
            yield session

    app = create_app(event_runtime_enabled=False)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_identity] = lambda: AuthIdentity(
        subject="manager-1",
        claims={},
    )
    with TestClient(app) as client:
        yield client, test_sessions
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _seed_manager_location(db: Session, *, location_id: str = "restaurant") -> None:
    role = Role(name="manager", permissions=["menu.manage"])
    staff = StaffAccount(id="manager-1", login_identifier="manager-1")
    location = Location(
        id=location_id,
        name="Restaurant",
        type="restaurant",
        service_availability="open",
        service_modes=["pickup"],
        hours={"monday": [{"open": "09:00", "close": "17:00"}]},
        capacity_per_slot=20,
    )
    db.add_all(
        [
            role,
            staff,
            location,
            StaffLocation(
                staff_account_id=staff.id,
                location_id=location.id,
                role_id=role.id,
                grantor_id=staff.id,
            ),
        ]
    )
    db.commit()


def _seed_manager_truck(db: Session) -> None:
    role = Role(name="location-manager", permissions=["location.manage"])
    staff = StaffAccount(id="manager-1", login_identifier="manager-1")
    location = Location(
        id="truck",
        name="Food Truck",
        type="food_truck",
        service_availability="closed",
        service_modes=["pickup"],
    )
    db.add_all(
        [
            role,
            staff,
            location,
            StaffLocation(
                staff_account_id=staff.id,
                location_id=location.id,
                role_id=role.id,
                grantor_id=staff.id,
            ),
        ]
    )
    db.commit()


def test_manager_can_update_location_menu(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        _seed_manager_location(db)

    response = client.put(
        "/api/v1/manager/locations/restaurant/menu",
        json=[
            {
                "id": "burger",
                "name": "Burger",
                "price": {"amountMinor": 1200, "currency": "USD"},
                "available": True,
                "dietaryAttributes": ["vegetarian"],
                "allergenInformation": "Contains wheat.",
                "description": "Fresh burger",
            }
        ],
    )

    assert response.status_code == 200
    data = response.json()
    assert data[0]["id"] == "burger"
    assert data[0]["price"] == {"amountMinor": 1200, "currency": "USD"}
    assert data[0]["available"] is True

    with test_sessions() as db:
        item = db.get(MenuItem, "burger")
        item_location = db.get(MenuItemLocation, ("restaurant", "burger"))
        assert item is not None
        assert item.name == "Burger"
        assert item_location is not None
        assert item_location.available is True
        assert item_location.price_minor == 1200
        assert item_location.currency == "USD"


def test_manager_menu_read_preserves_configured_unavailable_items(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        _seed_manager_location(db)
        db.add_all(
            [
                MenuItem(
                    id="burger",
                    name="Burger",
                    price_minor=1200,
                    currency="USD",
                    options=[
                        {
                            "id": "size",
                            "name": "Size",
                            "required": True,
                            "selections": [
                                {
                                    "id": "large",
                                    "name": "Large",
                                    "price_delta_minor": 300,
                                }
                            ],
                        }
                    ],
                ),
                MenuItem(
                    id="salad",
                    name="Salad",
                    price_minor=800,
                    currency="USD",
                ),
                MenuItemLocation(
                    location_id="restaurant",
                    menu_item_id="burger",
                    available=True,
                    price_minor=1200,
                    currency="USD",
                ),
                MenuItemLocation(
                    location_id="restaurant",
                    menu_item_id="salad",
                    available=False,
                    price_minor=800,
                    currency="USD",
                ),
            ]
        )
        db.commit()

    response = client.get("/api/v1/manager/locations/restaurant/menu")

    assert response.status_code == 200
    assert {item["id"]: item["available"] for item in response.json()} == {
        "burger": True,
        "salad": False,
    }
    burger = next(item for item in response.json() if item["id"] == "burger")
    assert burger["options"] == [
        {
            "id": "size",
            "name": "Size",
            "required": True,
            "minSelections": 1,
            "maxSelections": 1,
            "choices": [
                {
                    "id": "large",
                    "name": "Large",
                    "priceAdjustment": {"amountMinor": 300, "currency": "USD"},
                }
            ],
        }
    ]


def test_manager_can_update_location_operations(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        _seed_manager_location(db)

    response = client.patch(
        "/api/v1/manager/locations/restaurant/operations",
        json={
            "serviceAvailability": "closed",
            "serviceModes": ["pickup", "delivery"],
            "hours": {"tuesday": [{"open": "10:00", "close": "19:00"}]},
            "capacityPerSlot": 30,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["serviceAvailability"] == "closed"
    assert payload["serviceModes"] == ["pickup", "delivery"]
    assert payload["capacityPerSlot"] == 30

    with test_sessions() as db:
        location = db.get(Location, "restaurant")
        assert location is not None
        assert location.service_availability == "closed"
        assert location.service_modes == ["pickup", "delivery"]
        assert location.capacity_per_slot == 30
        assert location.hours == {"tuesday": [{"open": "10:00", "close": "19:00"}]}


def test_manager_inventory_is_location_scoped_and_returns_client_fields(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        role = Role(name="inventory-manager", permissions=["inventory.manage"])
        manager = StaffAccount(id="manager-1", login_identifier="manager-1")
        first = Location(
            id="restaurant-a",
            name="Restaurant A",
            type="restaurant",
            service_availability="open",
            service_modes=["pickup"],
        )
        second = Location(
            id="restaurant-b",
            name="Restaurant B",
            type="restaurant",
            service_availability="open",
            service_modes=["pickup"],
        )
        tomato = Ingredient(
            id="tomato",
            name="Tomatoes",
            unit_of_measure="lb",
            active=True,
            created_at="2026-11-21T12:00:00Z",
            updated_at="2026-11-21T12:00:00Z",
        )
        db.add_all([role, manager, first, second, tomato])
        db.flush()
        db.add_all(
            [
                StaffLocation(
                    staff_account_id=manager.id,
                    location_id=first.id,
                    role_id=role.id,
                    grantor_id=manager.id,
                ),
                InventoryBalance(
                    ingredient_id=tomato.id,
                    location_id=first.id,
                    quantity=4,
                    low_stock_threshold=5,
                    updated_at="2026-11-21T12:00:00Z",
                ),
                InventoryBalance(
                    ingredient_id=tomato.id,
                    location_id=second.id,
                    quantity=40,
                    low_stock_threshold=5,
                    updated_at="2026-11-21T12:00:00Z",
                ),
            ]
        )
        db.commit()

    response = client.get("/api/v1/manager/locations/restaurant-a/inventory")
    assert response.status_code == 200
    assert response.json() == [
        {
            "ingredientId": "tomato",
            "ingredientName": "Tomatoes",
            "locationId": "restaurant-a",
            "locationName": "Restaurant A",
            "quantity": 4,
            "unit": "lb",
            "lowStockThreshold": 5,
            "updatedAt": "2026-11-21T12:00:00Z",
            "belowThreshold": True,
        }
    ]

    updated = client.patch(
        "/api/v1/manager/locations/restaurant-a/inventory/tomato",
        json={"quantityDelta": 3, "reason": "receipt"},
    )
    assert updated.status_code == 200
    assert updated.json()["quantity"] == 7
    with test_sessions() as db:
        other = db.get(InventoryBalance, ("tomato", "restaurant-b"))
        assert other is not None
        assert other.quantity == 40


def test_manager_explicit_revocation_preserves_other_location_grants(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        manager_role = Role(name="staff-manager", permissions=["staff.manage"])
        staff_role = Role(name="staff")
        manager = StaffAccount(id="manager-1", login_identifier="manager-1")
        target = StaffAccount(id="staff-1", login_identifier="staff-1")
        first = Location(
            id="restaurant-a",
            name="Restaurant A",
            type="restaurant",
            service_availability="open",
            service_modes=["pickup"],
        )
        second = Location(
            id="restaurant-b",
            name="Restaurant B",
            type="restaurant",
            service_availability="open",
            service_modes=["pickup"],
        )
        db.add_all([manager_role, staff_role, manager, target, first, second])
        db.flush()
        db.add_all(
            [
                StaffLocation(
                    staff_account_id=manager.id,
                    location_id=first.id,
                    role_id=manager_role.id,
                    grantor_id=manager.id,
                ),
                StaffLocation(
                    staff_account_id=target.id,
                    location_id=first.id,
                    role_id=staff_role.id,
                    grantor_id=manager.id,
                ),
                StaffLocation(
                    staff_account_id=target.id,
                    location_id=second.id,
                    role_id=staff_role.id,
                    grantor_id=manager.id,
                ),
            ]
        )
        db.commit()

    response = client.put(
        "/api/v1/manager/staff/staff-1/locations",
        json=[{"locationId": "restaurant-a", "role": "staff", "revoked": True}],
    )

    assert response.status_code == 200
    with test_sessions() as db:
        grants = db.scalars(
            select(StaffLocation).where(StaffLocation.staff_account_id == "staff-1")
        ).all()
        by_location = {grant.location_id: grant for grant in grants}
        assert by_location["restaurant-a"].revoked_at is not None
        assert by_location["restaurant-b"].revoked_at is None


def test_manager_can_update_truck_position_and_stale_status(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        _seed_manager_truck(db)

    response = client.put(
        "/api/v1/manager/locations/truck/position",
        json={
            "coordinates": {"latitude": 41.7, "longitude": -87.4},
            "serviceAvailability": "open",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == "truck"
    assert payload["type"] == "food_truck"
    assert payload["coordinates"] == {"latitude": 41.7, "longitude": -87.4}
    assert payload["serviceAvailability"] == "open"
    assert payload["locationStale"] is False
    assert payload["locationUpdatedAt"] is not None

    with test_sessions() as db:
        location = db.get(Location, "truck")
        assert location is not None
        assert location.latitude == 41.7
        assert location.longitude == -87.4
        assert location.location_updated_at is not None
        location.location_updated_at = utcnow() - timedelta(minutes=16)
        db.commit()

    locations_response = client.get("/api/v1/locations")
    assert locations_response.status_code == 200
    stale_location = next(item for item in locations_response.json() if item["id"] == "truck")
    assert stale_location["coordinates"] == {"latitude": 41.7, "longitude": -87.4}
    assert stale_location["locationStale"] is True
    assert stale_location["serviceAvailability"] == "unavailable"
    with test_sessions() as db:
        location = db.get(Location, "truck")
        assert location is not None
        with pytest.raises(
            FulfillmentValidationError,
            match="Selected location is not accepting orders.",
        ):
            validate_fulfillment(
                db=db,
                location=location,
                fulfillment_method="pickup",
                at=utcnow(),
            )


def test_truck_position_update_requires_location_manager_and_truck(manager_api) -> None:
    client, test_sessions = manager_api
    with test_sessions() as db:
        _seed_manager_location(db)

    response = client.put(
        "/api/v1/manager/locations/restaurant/position",
        json={
            "coordinates": {"latitude": 41.7, "longitude": -87.4},
            "serviceAvailability": "open",
        },
    )

    assert response.status_code == 403

    with test_sessions() as db:
        grant = db.scalar(
            select(StaffLocation).where(
                StaffLocation.staff_account_id == "manager-1",
                StaffLocation.location_id == "restaurant",
            )
        )
        assert grant is not None
        db.delete(grant)
        role = Role(name="location-manager", permissions=["location.manage"])
        db.add(role)
        db.flush()
        db.add(
            StaffLocation(
                staff_account_id="manager-1",
                location_id="restaurant",
                role_id=role.id,
                grantor_id="manager-1",
            )
        )
        db.commit()

    response = client.put(
        "/api/v1/manager/locations/restaurant/position",
        json={
            "coordinates": {"latitude": 41.7, "longitude": -87.4},
            "serviceAvailability": "open",
        },
    )

    assert response.status_code == 422
