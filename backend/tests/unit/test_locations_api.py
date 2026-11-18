from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.common import utcnow
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation
from app.main import create_app


@pytest.fixture
def api() -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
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
    with TestClient(app) as client:
        yield client, test_sessions
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_list_locations_reports_live_status_and_truck_freshness(api) -> None:
    client, test_sessions = api
    now = utcnow()
    with test_sessions() as db:
        db.add_all(
            [
                Location(
                    id="restaurant",
                    name="Restaurant",
                    type="restaurant",
                    service_availability="open",
                    latitude=41.5,
                    longitude=-87.2,
                ),
                Location(
                    id="fresh-truck",
                    name="Fresh Truck",
                    type="food_truck",
                    service_availability="open",
                    latitude=41.6,
                    longitude=-87.3,
                    location_updated_at=now - timedelta(minutes=14),
                ),
                Location(
                    id="stale-truck",
                    name="Stale Truck",
                    type="food_truck",
                    service_availability="open",
                    latitude=41.7,
                    longitude=-87.4,
                    location_updated_at=now - timedelta(minutes=16),
                ),
                Location(
                    id="inactive",
                    name="Inactive",
                    type="restaurant",
                    service_availability="open",
                    active=False,
                ),
            ]
        )
        db.commit()

    response = client.get("/api/v1/locations")

    assert response.status_code == 200
    data = {location["id"]: location for location in response.json()}
    assert set(data) == {"restaurant", "fresh-truck", "stale-truck"}
    assert data["restaurant"]["locationStale"] is False
    assert data["fresh-truck"]["serviceAvailability"] == "open"
    assert data["fresh-truck"]["locationStale"] is False
    assert data["stale-truck"]["serviceAvailability"] == "unavailable"
    assert data["stale-truck"]["locationStale"] is True
    assert data["stale-truck"]["coordinates"] == {"latitude": 41.7, "longitude": -87.4}


def test_location_menu_uses_location_price_and_current_availability(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
            )
        )
        db.add_all(
            [
                MenuItem(
                    id="sandwich",
                    name="Sandwich",
                    description="Toasted sandwich",
                    price_minor=1000,
                    currency="USD",
                    options=[{
                        "id": "cheese",
                        "name": "Cheese",
                        "required": True,
                        "selections": [
                            {"id": "cheddar", "name": "Cheddar", "price_delta_minor": 50},
                        ],
                    }],
                    dietary_attributes=["vegetarian"],
                    nutrition={"calories": 450},
                    allergen_information="Contains wheat and dairy.",
                ),
                MenuItem(
                    id="soup",
                    name="Soup",
                    price_minor=700,
                    currency="USD",
                    active=True,
                ),
                MenuItem(
                    id="archived",
                    name="Archived",
                    price_minor=500,
                    currency="USD",
                    active=False,
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                MenuItemLocation(
                    location_id="restaurant",
                    menu_item_id="sandwich",
                    available=True,
                    price_minor=1250,
                    currency="USD",
                ),
                MenuItemLocation(
                    location_id="restaurant",
                    menu_item_id="soup",
                    available=False,
                ),
                MenuItemLocation(
                    location_id="restaurant",
                    menu_item_id="archived",
                    available=True,
                ),
            ]
        )
        db.commit()

    response = client.get("/api/v1/locations/restaurant/menu")

    assert response.status_code == 200
    menu = {item["id"]: item for item in response.json()}
    assert set(menu) == {"sandwich", "soup"}
    assert menu["sandwich"]["price"] == {"amountMinor": 1250, "currency": "USD"}
    assert menu["sandwich"]["available"] is True
    assert menu["sandwich"]["options"] == [{
        "id": "cheese",
        "name": "Cheese",
        "required": True,
        "minSelections": 1,
        "maxSelections": 1,
        "choices": [{
            "id": "cheddar",
            "name": "Cheddar",
            "priceAdjustment": {"amountMinor": 50, "currency": "USD"},
        }],
    }]
    assert menu["sandwich"]["nutrition"] == {"calories": 450}
    assert menu["soup"]["price"] == {"amountMinor": 700, "currency": "USD"}
    assert menu["soup"]["available"] is False


def test_stale_truck_menu_is_unavailable_and_unknown_location_is_404(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="truck",
                name="Truck",
                type="food_truck",
                service_availability="open",
                location_updated_at=utcnow() - timedelta(minutes=16),
            )
        )
        db.add(
            MenuItem(
                id="taco",
                name="Taco",
                price_minor=350,
                currency="USD",
            )
        )
        db.flush()
        db.add(
            MenuItemLocation(
                location_id="truck",
                menu_item_id="taco",
                available=True,
            )
        )
        db.commit()

    response = client.get("/api/v1/locations/truck/menu")
    assert response.status_code == 200
    assert response.json()[0]["available"] is False
    assert client.get("/api/v1/locations/missing/menu").status_code == 404
