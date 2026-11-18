from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.dining import DiningTable, DiningTableSession, TableAssignment
from app.domain.locations import Location
from app.domain.menu import MenuItem, MenuItemLocation
from app.domain.orders.models import Order, OrderItem
from app.events.models import EventRecord, OutboxRecord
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


@pytest.mark.parametrize("fulfillment", ["dine_in", "pickup"])
def test_order_saves_and_prices_selected_ingredients(api, fulfillment: str) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        db.add(
            MenuItem(
                id="burger",
                name="Burger",
                price_minor=1200,
                currency="USD",
                options=[{
                    "id": "toppings",
                    "name": "Toppings",
                    "selections": [
                        {"id": "extra-cheese", "name": "Extra cheese", "price_delta_minor": 100},
                    ],
                }],
            )
        )
        db.add(
            MenuItemLocation(
                location_id="restaurant",
                menu_item_id="burger",
                available=True,
                price_minor=1200,
                currency="USD",
            )
        )
        db.add(DiningTable(id="table-1", location_id="restaurant", table_label="A1"))
        db.add(DiningTableSession(table_id="table-1", guest_count=2, status="active"))
        db.commit()

    line = {"menuItemId": "burger", "quantity": 2, "optionIds": ["extra-cheese"]}
    if fulfillment == "dine_in":
        response = client.post("/api/v1/tables/table-1/orders", json={"items": [line]})
    else:
        response = client.post(
            "/api/v1/orders",
            headers={"Idempotency-Key": "customized-pickup-order"},
            json={
                "locationId": "restaurant",
                "fulfillmentMethod": "pickup",
                "items": [{**line, "unitPriceMinor": 1200}],
            },
        )

    assert response.status_code == 201
    payload = response.json()
    assert payload["locationId"] == "restaurant"
    assert payload["fulfillmentMethod"] == fulfillment
    assert payload["items"][0]["optionIds"] == ["extra-cheese"]
    assert payload["items"][0]["optionLabels"] == ["Extra cheese"]
    assert payload["total"] == {"amountMinor": 2600, "currency": "USD"}
    with test_sessions() as db:
        order = db.get(Order, payload["id"])
        assert order is not None
        assert order.items[0].line_total_minor == 2600
        assert order.items[0].selected_options == [
            {"option_id": "extra-cheese", "name": "Extra cheese"},
        ]


def test_submit_dine_in_order_rejects_inactive_table(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        db.add(
            MenuItem(
                id="burger",
                name="Burger",
                price_minor=1200,
                currency="USD",
            )
        )
        db.add(
            MenuItemLocation(
                location_id="restaurant",
                menu_item_id="burger",
                available=True,
                price_minor=1200,
                currency="USD",
            )
        )
        db.add(DiningTable(id="table-2", location_id="restaurant", table_label="B2", active=False))
        db.add(DiningTableSession(table_id="table-2", guest_count=2, status="ended"))
        db.commit()

    response = client.post(
        "/api/v1/tables/table-2/orders",
        json={"items": [{"menuItemId": "burger", "quantity": 1}]},
    )

    assert response.status_code == 409


def test_submit_service_request_creates_open_request(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        table = DiningTable(id="table-3", location_id="restaurant", table_label="C3")
        db.add(table)
        db.add(DiningTableSession(table_id="table-3", guest_count=2, status="active"))
        db.add(TableAssignment(table_id="table-3", staff_member_id="staff-1", status="assigned"))
        db.commit()

    response = client.post(
        "/api/v1/tables/table-3/service-requests",
        json={"requestType": "server", "note": "Can we get water?"},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["tableId"] == "table-3"
    assert payload["requestType"] == "server"
    assert payload["status"] == "open"
    assert payload["note"] == "Can we get water?"
    with test_sessions() as db:
        event = db.scalar(
            select(EventRecord).where(EventRecord.event_type == "service_request.created")
        )
        assert event is not None
        assert event.payload["data"]["requestId"] == payload["id"]
        assert event.payload["data"]["tableId"] == "table-3"
        assert event.payload["data"]["recipientStaffId"] == "staff-1"
        outbox = db.scalar(select(OutboxRecord).where(OutboxRecord.event_id == event.event_id))
        assert outbox is not None
        assert outbox.status == "pending"


def test_submit_service_request_rejects_note_over_500_chars(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        table = DiningTable(id="table-4", location_id="restaurant", table_label="D4")
        db.add(table)
        db.add(DiningTableSession(table_id="table-4", guest_count=2, status="active"))
        db.add(TableAssignment(table_id="table-4", staff_member_id="staff-1", status="assigned"))
        db.commit()

    response = client.post(
        "/api/v1/tables/table-4/service-requests",
        json={"requestType": "other", "note": "x" * 501},
    )

    assert response.status_code == 422


def test_review_table_bill_aggregates_open_dine_in_orders(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        table = DiningTable(id="table-5", location_id="restaurant", table_label="E5")
        db.add(table)
        db.add(DiningTableSession(table_id="table-5", guest_count=2, status="active"))
        db.add(
            Order(
                id="ord_1",
                location_id="restaurant",
                fulfillment_method="dine_in",
                table_id="table-5",
                status="pending_payment",
                subtotal_minor=1000,
                discount_minor=0,
                tax_minor=80,
                fees_minor=20,
                tip_minor=0,
                total_minor=1100,
                currency="USD",
                items=[
                    OrderItem(
                        id="line_1",
                        menu_item_id="burger",
                        item_name="Burger",
                        item_price_minor=1000,
                        quantity=1,
                        selected_options=[],
                        line_total_minor=1000,
                        currency="USD",
                    )
                ],
            )
        )
        db.commit()

    response = client.get("/api/v1/tables/table-5/bill")

    assert response.status_code == 200
    payload = response.json()
    assert payload["settled"] is False
    assert payload["subtotal"] == {"amountMinor": 1000, "currency": "USD"}
    assert payload["amountDueBeforeTip"] == {"amountMinor": 1100, "currency": "USD"}
    assert payload["lines"][0]["name"] == "Burger"


def test_checkout_table_bill_starts_hosted_payment(api) -> None:
    client, test_sessions = api
    with test_sessions() as db:
        db.add(
            Location(
                id="restaurant",
                name="Restaurant",
                type="restaurant",
                service_availability="open",
                service_modes=["pickup", "dine_in"],
            )
        )
        table = DiningTable(id="table-6", location_id="restaurant", table_label="F6")
        db.add(table)
        db.add(DiningTableSession(table_id="table-6", guest_count=2, status="active"))
        db.add(
            Order(
                id="ord_2",
                location_id="restaurant",
                fulfillment_method="dine_in",
                table_id="table-6",
                status="pending_payment",
                subtotal_minor=1200,
                discount_minor=0,
                tax_minor=96,
                fees_minor=0,
                tip_minor=0,
                total_minor=1296,
                currency="USD",
                items=[
                    OrderItem(
                        id="line_2",
                        menu_item_id="burger",
                        item_name="Burger",
                        item_price_minor=1200,
                        quantity=1,
                        selected_options=[],
                        line_total_minor=1200,
                        currency="USD",
                    )
                ],
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/tables/table-6/bill/checkout",
        headers={"Idempotency-Key": "tablebillcheckout1234"},
        json={"tip": {"amountMinor": 200, "currency": "USD"}},
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "checkout_started"
    assert payload["paymentAction"]["type"] == "checkout_redirect"
    assert payload["bill"]["total"] == {"amountMinor": 1496, "currency": "USD"}
