from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation
from app.domain.orders.models import Order, OrderItem, Payment
from app.main import create_app
from app.services.fulfillment import FulfillmentValidationError, validate_fulfillment
from app.services.orders import CheckoutValidationError, validate_checkout

NOW = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
SCHEDULED_TIME = datetime(2026, 11, 2, 16, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [("http://localhost:43591", True), ("http://example.test", False)],
)
def test_unhandled_error_respects_cors(origin: str, allowed: bool) -> None:
    app = create_app(event_runtime_enabled=False)

    @app.get("/test-unhandled-error")
    async def fail() -> None:
        raise RuntimeError("test error")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-unhandled-error", headers={"Origin": origin})

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)


@pytest.fixture
def database() -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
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


def _location(**overrides: object) -> Location:
    return Location(
        id="restaurant",
        name="Restaurant",
        type="restaurant",
        service_availability="open",
        timezone="America/Chicago",
        latitude=41.5,
        longitude=-87.2,
        **overrides,
    )


def test_delivery_radius_accepts_inside_and_recommends_pickup_outside(database) -> None:
    _, sessions = database
    with sessions() as db:
        restaurant = _location(
            service_modes=["pickup", "delivery"],
            delivery_radius_km=5,
        )
        truck = Location(
            id="pickup-only",
            name="Pickup Location",
            type="restaurant",
            service_availability="open",
            service_modes=["pickup"],
        )
        db.add_all([restaurant, truck])
        db.commit()

        validate_fulfillment(
            db=db,
            location=restaurant,
            fulfillment_method="delivery",
            delivery_address="123 Main Street",
            delivery_latitude=41.51,
            delivery_longitude=-87.2,
            at=NOW,
        )

        with pytest.raises(FulfillmentValidationError, match="Delivery is unavailable") as error:
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="delivery",
                delivery_address="123 Main Street",
                delivery_latitude=42.0,
                delivery_longitude=-87.2,
                at=NOW,
            )

    assert error.value.alternatives == [
        {
            "locationId": "pickup-only",
            "locationName": "Pickup Location",
            "fulfillmentMethod": "pickup",
        },
        {
            "locationId": "restaurant",
            "locationName": "Restaurant",
            "fulfillmentMethod": "pickup",
        },
    ]


def test_delivery_and_scheduling_fail_closed_without_configuration(database) -> None:
    _, sessions = database
    with sessions() as db:
        restaurant = _location(service_modes=["pickup", "delivery"])
        db.add(restaurant)
        db.commit()

        with pytest.raises(FulfillmentValidationError, match="Delivery is unavailable"):
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="delivery",
                delivery_address="123 Main Street",
                delivery_latitude=41.51,
                delivery_longitude=-87.2,
                at=NOW,
            )

        with pytest.raises(FulfillmentValidationError, match="hours are not configured"):
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="pickup",
                requested_fulfillment_at=SCHEDULED_TIME,
                at=NOW,
            )


def test_scheduled_orders_require_configured_hours_and_valid_15_minute_slots(database) -> None:
    _, sessions = database
    with sessions() as db:
        restaurant = _location(
            hours={"monday": [{"open": "09:00", "close": "11:00"}]},
        )
        db.add(restaurant)
        db.commit()

        validate_fulfillment(
            db=db,
            location=restaurant,
            fulfillment_method="pickup",
            requested_fulfillment_at=SCHEDULED_TIME,
            at=NOW,
        )

        with pytest.raises(FulfillmentValidationError, match="15-minute increments") as error:
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="pickup",
                requested_fulfillment_at=datetime(2026, 11, 2, 16, 10, tzinfo=UTC),
                at=NOW,
            )

        assert error.value.alternatives[0]["requestedFulfillmentAt"] == "2026-11-02T16:15:00Z"

        restaurant.hours = None
        with pytest.raises(FulfillmentValidationError, match="hours are not configured"):
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="pickup",
                requested_fulfillment_at=SCHEDULED_TIME,
                at=NOW,
            )

        restaurant.hours = {
            "monday": [{"open": "09:00", "close": "11:00"}],
            "tuesday": [{"open": "09:00", "close": "11:00"}],
        }
        with pytest.raises(FulfillmentValidationError, match="outside the location's operating hours") as error:
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="pickup",
                requested_fulfillment_at=datetime(2026, 11, 2, 18, 0, tzinfo=UTC),
                at=NOW,
            )

        assert error.value.alternatives[0]["requestedFulfillmentAt"] == "2026-11-03T15:00:00Z"


def test_scheduled_capacity_rejects_full_slot_and_suggests_next_slot(database) -> None:
    _, sessions = database
    with sessions() as db:
        restaurant = _location(
            hours={"monday": [{"open": "09:00", "close": "11:00"}]},
            capacity_per_slot=1,
        )
        existing_order = Order(
            id="existing-order",
            location_id=restaurant.id,
            requested_fulfillment_at=SCHEDULED_TIME,
            status="accepted",
            subtotal_minor=100,
            total_minor=100,
            currency="USD",
            items=[
                OrderItem(
                    menu_item_id="burger",
                    item_name="Burger",
                    item_price_minor=100,
                    quantity=1,
                    currency="USD",
                )
            ],
        )
        db.add_all([restaurant, existing_order])
        db.commit()

        with pytest.raises(FulfillmentValidationError, match="time is full") as error:
            validate_fulfillment(
                db=db,
                location=restaurant,
                fulfillment_method="pickup",
                requested_fulfillment_at=SCHEDULED_TIME,
                at=NOW,
            )

    assert error.value.alternatives[0]["requestedFulfillmentAt"] == "2026-11-02T16:15:00Z"


def test_checkout_rejects_menu_item_without_location_availability(database) -> None:
    _, sessions = database
    with sessions() as db:
        restaurant = _location()
        menu_item = MenuItem(
            id="burger",
            name="Burger",
            price_minor=1000,
            currency="USD",
        )
        db.add_all([restaurant, menu_item])
        db.commit()

        with pytest.raises(CheckoutValidationError, match="unavailable at the selected location"):
            validate_checkout(
                items=[{"menu_item_id": "burger", "quantity": 1, "unit_price_minor": 1000}],
                location=restaurant,
                location_id=restaurant.id,
                fulfillment_method="pickup",
                db=db,
            )


def test_delivery_area_failure_is_returned_before_order_or_payment_creation(database) -> None:
    client, sessions = database
    with sessions() as db:
        restaurant = _location(
            service_modes=["pickup", "delivery"],
            delivery_radius_km=5,
        )
        menu_item = MenuItem(
            id="burger",
            name="Burger",
            price_minor=1000,
            currency="USD",
        )
        db.add_all([restaurant, menu_item])
        db.flush()
        db.add(
            MenuItemLocation(
                location_id=restaurant.id,
                menu_item_id=menu_item.id,
                available=True,
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/orders",
        headers={"Idempotency-Key": "fulfillment-test-key-001"},
        json={
            "locationId": "restaurant",
            "fulfillmentMethod": "delivery",
            "deliveryAddress": "123 Main Street",
            "deliveryLatitude": 42.0,
            "deliveryLongitude": -87.2,
            "items": [{"menuItemId": "burger", "quantity": 1}],
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"]["alternatives"][0]["fulfillmentMethod"] == "pickup"
    with sessions() as db:
        assert db.scalar(select(func.count(Order.id))) == 0
        assert db.scalar(select(func.count(Payment.id))) == 0
