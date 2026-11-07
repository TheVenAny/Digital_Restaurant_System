from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.domain.orders.models import Order, OrderItem, OrderStatusUpdate, Payment
from app.domain.orders.webhooks import ProcessedPaymentWebhook
from app.integrations.payments import StripeHostedCheckoutGateway
from app.main import create_app

WEBHOOK_SECRET = "test-webhook-secret"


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
def webhook_client(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    monkeypatch.setenv("PAYMENT_PROVIDER", "stripe")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", WEBHOOK_SECRET)
    app = create_app(event_runtime_enabled=False)

    def override_get_db() -> Iterator[Session]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def pending_payment(session_factory: sessionmaker[Session]) -> None:
    with session_factory.begin() as db:
        order = Order(
            id="ord_123",
            location_id="loc_1",
            subtotal_minor=2500,
            total_minor=2500,
            currency="USD",
            items=[
                OrderItem(
                    menu_item_id="item_1",
                    item_name="Meal",
                    item_price_minor=2500,
                )
            ],
        )
        db.add(order)
        db.add(
            Payment(
                id="pay_123",
                order_id=order.id,
                provider="stripe",
                provider_payment_reference="cs_test_123",
                amount_minor=2500,
                currency="USD",
                status="requires_action",
            )
        )


def _event(
    *,
    amount_minor: int = 2500,
    payment_status: str = "paid",
    event_id: str = "evt_123",
) -> dict[str, Any]:
    return {
        "id": event_id,
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_123",
                "amount_total": amount_minor,
                "currency": "usd",
                "payment_status": payment_status,
                "metadata": {"order_id": "ord_123"},
            }
        },
    }


def _signed_payload(
    event: dict[str, Any],
    *,
    secret: str = WEBHOOK_SECRET,
    timestamp: int | None = None,
) -> tuple[bytes, str]:
    payload = json.dumps(event, separators=(",", ":")).encode()
    signed_at = int(time.time()) if timestamp is None else timestamp
    signed_content = str(signed_at).encode() + b"." + payload
    digest = hmac.new(secret.encode(), signed_content, hashlib.sha256).hexdigest()
    return payload, f"t={signed_at},v1={digest}"


def _post_event(
    client: TestClient,
    event: dict[str, Any],
    *,
    signature: str | None = None,
) -> object:
    payload, generated_signature = _signed_payload(event)
    return client.post(
        "/api/v1/webhooks/payments/stripe",
        content=payload,
        headers={
            "content-type": "application/json",
            "stripe-signature": signature or generated_signature,
        },
    )


def test_paid_webhook_authenticates_and_accepts_order(
    webhook_client: TestClient,
    session_factory: sessionmaker[Session],
    pending_payment: None,
) -> None:
    response = _post_event(webhook_client, _event())

    assert response.status_code == 204
    with session_factory() as db:
        payment = db.get(Payment, "pay_123")
        order = db.get(Order, "ord_123")
        assert payment is not None and payment.status == "paid"
        assert order is not None and order.status == "accepted"
        updates = db.scalars(
            select(OrderStatusUpdate).where(OrderStatusUpdate.order_id == order.id)
        ).all()
        assert len(updates) == 1
        assert updates[0].previous_status == "pending_payment"
        assert updates[0].new_status == "accepted"
        assert db.scalar(select(func.count()).select_from(ProcessedPaymentWebhook)) == 1


def test_duplicate_webhook_is_acknowledged_without_reapplying(
    webhook_client: TestClient,
    session_factory: sessionmaker[Session],
    pending_payment: None,
) -> None:
    event = _event()
    assert _post_event(webhook_client, event).status_code == 204
    assert _post_event(webhook_client, event).status_code == 204

    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(ProcessedPaymentWebhook)) == 1
        assert db.scalar(select(func.count()).select_from(OrderStatusUpdate)) == 1


def test_webhook_rejects_mismatched_amount_without_recording_event(
    webhook_client: TestClient,
    session_factory: sessionmaker[Session],
    pending_payment: None,
) -> None:
    response = _post_event(webhook_client, _event(amount_minor=2499))

    assert response.status_code == 400
    with session_factory() as db:
        payment = db.get(Payment, "pay_123")
        order = db.get(Order, "ord_123")
        assert payment is not None and payment.status == "requires_action"
        assert order is not None and order.status == "pending_payment"
        assert db.scalar(select(func.count()).select_from(ProcessedPaymentWebhook)) == 0


def test_webhook_rejects_invalid_and_expired_signatures(
    webhook_client: TestClient,
) -> None:
    event = _event()
    _, valid_signature = _signed_payload(event)
    invalid = _post_event(
        webhook_client,
        event,
        signature=valid_signature[:-1] + ("0" if valid_signature[-1] != "0" else "1"),
    )
    assert invalid.status_code == 400

    _, expired_signature = _signed_payload(event, timestamp=int(time.time()) - 301)
    expired = _post_event(webhook_client, event, signature=expired_signature)
    assert expired.status_code == 400


def test_webhook_fails_closed_when_secret_is_not_configured(
    webhook_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("STRIPE_WEBHOOK_SECRET")

    response = _post_event(webhook_client, _event())

    assert response.status_code == 503


def test_gateway_requires_a_secret_and_does_not_use_event_id_as_payment_reference() -> None:
    gateway = StripeHostedCheckoutGateway()
    payload, signature = _signed_payload(_event())
    with pytest.raises(ValueError, match="not configured"):
        gateway.verify_webhook(payload, signature)

    signed_gateway = StripeHostedCheckoutGateway(webhook_secret=WEBHOOK_SECRET)
    event = _event()
    verified = signed_gateway.verify_webhook(payload, signature)
    outcome = signed_gateway.normalize_outcome(verified)
    assert outcome["provider_payment_reference"] == "cs_test_123"
    assert outcome["provider_payment_reference"] != event["id"]


def test_gateway_rejects_non_integer_payment_amount() -> None:
    gateway = StripeHostedCheckoutGateway(webhook_secret=WEBHOOK_SECRET)
    event = _event(amount_minor=2500)
    event["data"]["object"]["amount_total"] = 2500.5
    payload, signature = _signed_payload(event)

    with pytest.raises(TypeError, match="must be an integer"):
        gateway.normalize_outcome(gateway.verify_webhook(payload, signature))


def test_failed_webhook_marks_payment_failed_without_accepting_order(
    webhook_client: TestClient,
    session_factory: sessionmaker[Session],
    pending_payment: None,
) -> None:
    response = _post_event(
        webhook_client,
        {
            **_event(payment_status="unpaid"),
            "type": "checkout.session.async_payment_failed",
        },
    )

    assert response.status_code == 204
    with session_factory() as db:
        payment = db.get(Payment, "pay_123")
        order = db.get(Order, "ord_123")
        assert payment is not None and payment.status == "failed"
        assert order is not None and order.status == "pending_payment"
        assert db.scalar(select(func.count()).select_from(OrderStatusUpdate)) == 0
