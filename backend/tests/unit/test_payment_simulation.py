from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.common import utcnow
from app.domain.orders.models import Order, OrderItem, OrderStatusUpdate, Payment
from app.domain.orders.notifications import OrderNotificationConsent, OrderNotificationJob
from app.integrations.messaging import DeliveryRecord, InMemoryMessagingAdapter, MessageRequest
from app.main import create_app
from app.workers.notifications import process_order_notification_jobs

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
def client(session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LOCAL_TEST_CHECKOUT", "true")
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


def test_test_checkout_is_advertised_only_when_enabled(
    client: TestClient, pending_order: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = "/api/v1/orders/ord_sim_1"
    assert client.get(url).json()["paymentAction"] == {"type": "local_test_checkout"}

    monkeypatch.setenv("APP_ENV", "production")
    assert client.get(url).json()["paymentAction"] is None
    assert _simulate(client).status_code == 404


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


def test_order_notifications_require_verification_retry_and_honor_opt_out(
    client: TestClient,
    session_factory: sessionmaker[Session],
    pending_order: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JWT_SECRET", "local-notification-test-secret-at-least-32-bytes")
    monkeypatch.setenv("JWT_ISSUER", "https://restaurant.example.test")
    monkeypatch.setenv("JWT_AUDIENCE", "restaurant-api")
    headers = {"X-Order-Access-Token": GUEST_TOKEN}
    order_path = "/api/v1/orders/ord_sim_1"
    preferences = order_path + "/notifications"
    confirmation = "/api/v1/orders/notifications/verify"
    assert client.put(preferences, json={"channels": ["email"]}).status_code == 403
    assert client.put(preferences, json={"channels": ["email"]}, headers=headers).status_code == 422
    assert client.put(preferences, json={
        "channels": ["email", "text"],
        "email": "guest@example.test",
        "phone": "+1 (202) 555-0123",
    }, headers=headers).status_code == 204

    class Gateway(InMemoryMessagingAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.messages: list[MessageRequest] = []
            self.retry_keys: list[str] = []

        def send(self, message: MessageRequest) -> DeliveryRecord:
            if message.channel == "email" and message.metadata["event_type"] == "accepted":
                self.retry_keys.append(message.canonical_key())
                if len(self.retry_keys) == 1:
                    delivery = DeliveryRecord("failed", message.order_id, "accepted", "email", message.destination)
                    delivery.mark_failed(error="retryable")
                    return delivery
            self.messages.append(message)
            return super().send(message)

    gateway = Gateway()

    def send(now=None):
        return process_order_notification_jobs(
            session_factory, gateway, public_api_base="https://restaurant.example.test/api/v1", now=now
        )

    assert send() == 0
    assert _simulate(client).status_code == 200
    assert _simulate(client).status_code == 200
    assert send() == 2
    assert send() == 0
    assert {message.channel for message in gateway.messages} == {"email", "text"}
    assert {message.destination for message in gateway.messages} == {"guest@example.test", "+12025550123"}
    assert all(message.metadata["event_type"] == "verify_destination" for message in gateway.messages)
    tokens = {message.channel: message.body.rsplit("#", 1)[1] for message in gateway.messages}
    assert client.get(confirmation).headers["cache-control"] == "no-store"
    assert client.post(confirmation, json={"token": "invalid"}).status_code == 404
    for token in tokens.values():
        assert client.post(confirmation, json={"token": token}).status_code == 204
        assert client.post(confirmation, json={"token": token}).status_code == 204

    assert send() == 1  # Text accepted; email failed and remains queued.
    assert send() == 0  # Honor the retry delay.
    assert send(utcnow() + timedelta(seconds=31)) == 1
    assert len(gateway.retry_keys) == 2 and len(set(gateway.retry_keys)) == 1
    assert len(gateway.sent) == 4

    assert client.put(preferences, json={"channels": ["email"]}, headers=headers).status_code == 204
    assert client.post(confirmation, json={"token": tokens["text"]}).status_code == 404
    with session_factory.begin() as db:
        order = db.get_one(Order, "ord_sim_1")
        order.status = "preparing"
        db.add(OrderStatusUpdate(
            order_id=order.id, previous_status="accepted", new_status="preparing", actor="staff:1",
        ))
    assert send() == 1
    assert gateway.messages[-1].channel == "email"
    assert gateway.messages[-1].metadata["event_type"] == "preparing"
    with session_factory() as db:
        consent = db.scalars(select(OrderNotificationConsent)).one()
        assert consent.channel == "email" and consent.verified_at is not None
        assert db.scalars(select(OrderNotificationJob).where(
            OrderNotificationJob.channel == "email", OrderNotificationJob.event_type == "accepted"
        )).one().attempts == 2
    tracker = client.get(order_path, headers=headers)
    assert tracker.json()["status"] == "preparing"
    assert "guest@example.test" not in tracker.text and "+12025550123" not in tracker.text
