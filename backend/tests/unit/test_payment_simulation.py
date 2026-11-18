from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.orders.models import Order, OrderItem, OrderStatusUpdate, Payment
from app.main import create_app

GUEST_TOKEN = "guest-tracking-token-123"


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    app = create_app(event_runtime_enabled=False)

    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def pending_order(session_factory: sessionmaker[Session]) -> None:
    with session_factory.begin() as db:
        order = Order(
            id="ord_sim_1",
            guest_reference=GUEST_TOKEN,
            location_id="loc_1",
            status="pending_payment",
            subtotal_minor=2500,
            total_minor=2500,
            currency="USD",
            items=[
                OrderItem(
                    menu_item_id="item_1",
                    item_name="Meal",
                    item_price_minor=2500,
                    quantity=1,
                    line_total_minor=2500,
                )
            ],
        )
        db.add(order)
        db.add(
            Payment(
                id="pay_sim_1",
                order_id=order.id,
                provider="stripe",
                provider_payment_reference="checkout_ord_sim_1",
                amount_minor=2500,
                currency="USD",
                status="requires_action",
            )
        )


def _simulate(client: TestClient, *, token: str | None = GUEST_TOKEN) -> object:
    headers = {"X-Order-Access-Token": token} if token is not None else {}
    return client.post(
        "/api/v1/orders/ord_sim_1/payment/simulate",
        json={"outcome": "paid"},
        headers=headers,
    )


def test_simulated_payment_marks_order_paid_and_accepted(
    client: TestClient,
    session_factory: sessionmaker[Session],
    pending_order: None,
) -> None:
    response = _simulate(client)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["paymentStatus"] == "paid"

    with session_factory() as db:
        payment = db.get(Payment, "pay_sim_1")
        order = db.get(Order, "ord_sim_1")
        assert payment is not None and payment.status == "paid"
        assert order is not None and order.status == "accepted"
        updates = db.scalars(
            select(OrderStatusUpdate).where(OrderStatusUpdate.order_id == "ord_sim_1")
        ).all()
        assert len(updates) == 1
        assert updates[0].previous_status == "pending_payment"
        assert updates[0].new_status == "accepted"


def test_simulated_payment_is_idempotent(
    client: TestClient,
    session_factory: sessionmaker[Session],
    pending_order: None,
) -> None:
    assert _simulate(client).status_code == 200
    second = _simulate(client)

    assert second.status_code == 200
    assert second.json()["paymentStatus"] == "paid"
    with session_factory() as db:
        updates = db.scalars(
            select(OrderStatusUpdate).where(OrderStatusUpdate.order_id == "ord_sim_1")
        ).all()
        assert len(updates) == 1


def test_simulated_payment_requires_order_access(
    client: TestClient,
    pending_order: None,
) -> None:
    assert _simulate(client, token=None).status_code == 403
    assert _simulate(client, token="wrong-token").status_code == 403


def test_simulated_failed_payment_keeps_order_pending(
    client: TestClient,
    session_factory: sessionmaker[Session],
    pending_order: None,
) -> None:
    response = client.post(
        "/api/v1/orders/ord_sim_1/payment/simulate",
        json={"outcome": "failed"},
        headers={"X-Order-Access-Token": GUEST_TOKEN},
    )

    assert response.status_code == 200
    assert response.json()["paymentStatus"] == "failed"
    with session_factory() as db:
        order = db.get(Order, "ord_sim_1")
        assert order is not None and order.status == "pending_payment"
