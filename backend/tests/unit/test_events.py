from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.jwt import AuthIdentity
from app.db.base import Base
from app.db.session import get_db
from app.domain.orders.models import Order, OrderItem
from app.domain.staff import Role, StaffAccount, StaffLocation
from app.events.authorization import build_subscription_authorizer
from app.events.models import EventRecord, OutboxRecord
from app.events.outbox import EventEnvelope, EventStore, ReplayUnavailable, ResourceRef
from app.events.relay import EVENTS_CHANNEL, OutboxDispatcher
from app.events.websocket import SubscriptionError, WebSocketSubscriptionManager
from app.main import create_app


class RedisRecorder:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def publish(self, channel: str, message: str) -> int:
        self.messages.append((channel, message))
        return 1


class RedisFailure:
    def publish(self, channel: str, message: str) -> int:
        raise ConnectionError("Redis unavailable")


class RedisFailFirst:
    def __init__(self) -> None:
        self.calls = 0
        self.messages: list[tuple[str, str]] = []

    def publish(self, channel: str, message: str) -> int:
        self.calls += 1
        if self.calls == 1:
            raise ConnectionError("Transient failure")
        self.messages.append((channel, message))
        return 1


class FakeWebSocket:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []
        self.closed: list[int] = []

    async def send_json(self, payload: dict[str, object]) -> None:
        self.messages.append(payload)

    async def close(self, code: int) -> None:
        self.closed.append(code)


@pytest.fixture
def session_factory(tmp_path):
    database = tmp_path / "events.sqlite"
    engine = create_engine(f"sqlite:///{database}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    yield factory
    engine.dispose()


def test_event_and_outbox_share_the_callers_transaction(session_factory) -> None:
    store = EventStore()

    with session_factory() as session:
        store.append(session, "order.created", "order", "order-1", location_id="loc-1")
        session.flush()
        session.rollback()

    with session_factory() as session:
        assert session.scalar(select(EventRecord)) is None
        assert session.scalar(select(OutboxRecord)) is None

        envelope = store.append(session, "order.created", "order", "order-1", location_id="loc-1")
        session.commit()

    with session_factory() as session:
        event = session.scalar(select(EventRecord).where(EventRecord.event_id == envelope.event_id))
        outbox = session.scalar(
            select(OutboxRecord).where(OutboxRecord.event_id == envelope.event_id)
        )
        assert event is not None
        assert outbox is not None
        assert outbox.status == "pending"


@pytest.mark.parametrize(
    "sensitive_data",
    [
        {"email": "customer@example.test"},
        {"customer": {"cardNumber": "4111111111111111"}},
        {"tracking_token": "private-capability"},
    ],
)
def test_event_envelopes_reject_sensitive_fields(
    session_factory, sensitive_data: dict[str, object]
) -> None:
    with (
        session_factory() as session,
        pytest.raises(ValueError, match="prohibited sensitive field"),
    ):
        EventStore().append(
            session,
            "order.status_changed",
            "order",
            "order-1",
            data=sensitive_data,
        )


def test_dispatch_publishes_only_committed_outbox_records(session_factory) -> None:
    store = EventStore()
    redis = RedisRecorder()
    dispatcher = OutboxDispatcher(session_factory, redis)

    with session_factory() as session:
        store.append(
            session,
            "order.status_changed",
            "order",
            "order-1",
            location_id="loc-1",
            data={"status": "preparing"},
        )
        session.flush()
        assert dispatcher.dispatch_batch() == 0
        assert redis.messages == []
        session.commit()

    assert dispatcher.dispatch_batch() == 1
    assert len(redis.messages) == 1
    channel, encoded = redis.messages[0]
    assert channel == EVENTS_CHANNEL
    assert json.loads(encoded)["eventType"] == "order.status_changed"

    with session_factory() as session:
        outbox = session.scalar(select(OutboxRecord))
        assert outbox is not None
        assert outbox.status == "published"
        assert outbox.published_at is not None


def test_failed_redis_publish_keeps_outbox_pending_for_retry(session_factory) -> None:
    store = EventStore()
    with session_factory() as session:
        store.append(session, "order.created", "order", "order-1")
        session.commit()

    assert OutboxDispatcher(session_factory, RedisFailure()).dispatch_batch() == 0

    with session_factory() as session:
        outbox = session.scalar(select(OutboxRecord))
        assert outbox is not None
        assert outbox.status == "pending"
        assert outbox.attempts == 1
        assert outbox.last_error == "Redis unavailable"


def test_failed_event_blocks_later_events_for_same_resource(session_factory) -> None:
    store = EventStore()
    with session_factory() as session:
        first = store.append(session, "order.created", "order", "order-1")
        second = store.append(session, "order.status_changed", "order", "order-1")
        other_order = store.append(session, "order.created", "order", "order-2")
        session.commit()

    redis = RedisFailFirst()
    assert OutboxDispatcher(session_factory, redis).dispatch_batch() == 1
    assert [json.loads(message)["eventId"] for _, message in redis.messages] == [
        other_order.event_id
    ]

    with session_factory() as session:
        first_record = session.scalar(
            select(OutboxRecord).where(OutboxRecord.event_id == first.event_id)
        )
        second_record = session.scalar(
            select(OutboxRecord).where(OutboxRecord.event_id == second.event_id)
        )
        assert first_record is not None and first_record.status == "pending"
        assert second_record is not None and second_record.status == "pending"


def test_replay_is_ordered_and_rejects_foreign_or_missing_cursor(session_factory) -> None:
    store = EventStore()
    with session_factory() as session:
        first = store.append(session, "order.created", "order", "order-1", location_id="loc-1")
        second = store.append(
            session,
            "order.status_changed",
            "order",
            "order-1",
            location_id="loc-1",
            data={"status": "preparing"},
        )
        store.append(session, "order.created", "order", "order-2", location_id="loc-1")
        session.commit()

    with session_factory() as session:
        events = store.replay(
            session,
            resource_kind="order",
            resource_id="order-1",
            after_event_id=first.event_id,
        )
        assert [event.event_id for event in events] == [second.event_id]
        with pytest.raises(ReplayUnavailable):
            store.replay(
                session,
                resource_kind="order",
                resource_id="order-2",
                after_event_id=first.event_id,
            )
        with pytest.raises(ReplayUnavailable):
            store.replay(
                session,
                resource_kind="order",
                resource_id="order-1",
                after_event_id="missing-event",
            )


def test_location_operations_replay_includes_inventory_events(session_factory) -> None:
    store = EventStore()
    with session_factory() as session:
        cursor = store.append(
            session,
            "location.availability_changed",
            "location",
            "loc-1",
            location_id="loc-1",
        )
        low_stock = store.append(
            session,
            "inventory.low_stock",
            "ingredient",
            "ing-1",
            location_id="loc-1",
        )
        session.commit()

    with session_factory() as session:
        events = store.replay(
            session,
            resource_kind="location_operations",
            resource_id="loc-1",
            location_id="loc-1",
            after_event_id=cursor.event_id,
        )
        assert [event.event_id for event in events] == [low_stock.event_id]


def test_subscriptions_require_authorization_and_reauthorize_delivery() -> None:
    manager = WebSocketSubscriptionManager()
    identity = AuthIdentity(subject="staff-1", claims={})
    websocket = FakeWebSocket()
    authorized = [True]
    checks: list[str] = []

    async def authorizer(
        actor: AuthIdentity, kind: str, resource_id: str, location_id: str | None
    ) -> bool:
        checks.append(f"{actor.subject}:{kind}:{resource_id}:{location_id}")
        return authorized[0]

    async def run() -> None:
        with pytest.raises(SubscriptionError):
            await manager.subscribe(
                websocket,
                identity,
                {"resource": {"kind": "order", "id": "order-1"}},
                authorizer=None,
            )

        confirmation = await manager.subscribe(
            websocket,
            identity,
            {
                "type": "subscribe",
                "requestId": "request-1",
                "resource": {"kind": "order", "id": "order-1"},
            },
            authorizer=authorizer,
        )
        assert confirmation["type"] == "subscribed"

        event = EventEnvelope(
            event_id="event-1",
            event_type="order.status_changed",
            occurred_at=datetime.now(UTC),
            resource=ResourceRef("order", "order-1", "loc-1"),
            data={"status": "preparing"},
        )
        await manager.broadcast(event)
        assert websocket.messages == [event.to_dict()]

        authorized[0] = False
        await manager.broadcast(event)
        assert len(websocket.messages) == 1
        assert websocket.closed == [1008]
        assert len(checks) == 3

    asyncio.run(run())


def test_database_subscription_authorizer_checks_ownership_and_live_grants(
    session_factory,
) -> None:
    with session_factory() as session:
        role = Role(id="role-staff", name="staff")
        staff = StaffAccount(
            id="staff-1",
            login_identifier="staff-1@example.test",
        )
        inactive_staff = StaffAccount(
            id="staff-inactive",
            login_identifier="staff-inactive@example.test",
            status="inactive",
        )
        session.add_all([role, staff, inactive_staff])
        session.flush()
        session.add_all(
            [
                StaffLocation(
                    id="grant-staff-1",
                    staff_account_id=staff.id,
                    location_id="loc-1",
                    role_id=role.id,
                ),
                StaffLocation(
                    id="grant-staff-inactive",
                    staff_account_id=inactive_staff.id,
                    location_id="loc-1",
                    role_id=role.id,
                ),
                Order(
                    id="order-1",
                    customer_id="customer-1",
                    location_id="loc-1",
                    currency="USD",
                    items=[
                        OrderItem(
                            id="order-item-1",
                            order_id="order-1",
                            menu_item_id="item-1",
                            item_name="Test item",
                            currency="USD",
                        )
                    ],
                ),
            ]
        )
        session.commit()

    authorize = build_subscription_authorizer(session_factory)
    customer = AuthIdentity(subject="customer-1", claims={})
    staff_identity = AuthIdentity(subject="staff-1", claims={})
    inactive_identity = AuthIdentity(subject="staff-inactive", claims={})

    assert authorize(customer, "order", "order-1", None)
    assert authorize(staff_identity, "order", "order-1", "loc-1")
    assert authorize(staff_identity, "location_operations", "loc-1", "loc-1")
    assert not authorize(staff_identity, "location_operations", "loc-2", "loc-2")
    assert not authorize(staff_identity, "location_operations", "loc-1", "loc-2")
    assert not authorize(inactive_identity, "location_operations", "loc-1", "loc-1")


def test_location_subscription_is_scoped_to_authorized_location() -> None:
    manager = WebSocketSubscriptionManager()
    identity = AuthIdentity(subject="staff-1", claims={})
    websocket = FakeWebSocket()
    checks: list[tuple[str, str | None]] = []

    async def authorizer(
        actor: AuthIdentity, kind: str, resource_id: str, location_id: str | None
    ) -> bool:
        checks.append((resource_id, location_id))
        return location_id == "loc-1"

    async def run() -> None:
        await manager.subscribe(
            websocket,
            identity,
            {
                "requestId": "staff-queue-1",
                "resource": {"kind": "staff_queue", "id": "loc-1"},
            },
            authorizer=authorizer,
        )
        await manager.broadcast(
            EventEnvelope(
                event_id="allowed",
                event_type="order.created",
                occurred_at=datetime.now(UTC),
                resource=ResourceRef("order", "order-1", "loc-1"),
            )
        )
        await manager.broadcast(
            EventEnvelope(
                event_id="other-location",
                event_type="order.created",
                occurred_at=datetime.now(UTC),
                resource=ResourceRef("order", "order-2", "loc-2"),
            )
        )
        assert [message["eventId"] for message in websocket.messages] == ["allowed"]

        with pytest.raises(SubscriptionError):
            await manager.subscribe(
                websocket,
                identity,
                {
                    "requestId": "staff-queue-2",
                    "resource": {"kind": "staff_queue", "id": "loc-2"},
                },
                authorizer=authorizer,
            )

    asyncio.run(run())
    assert checks == [
        ("loc-1", "loc-1"),
        ("loc-1", "loc-1"),
        ("loc-2", "loc-2"),
    ]


def test_dining_events_are_delivered_only_to_assigned_staff() -> None:
    manager = WebSocketSubscriptionManager()
    assigned_identity = AuthIdentity(subject="staff-1", claims={})
    other_identity = AuthIdentity(subject="staff-2", claims={})
    assigned_websocket = FakeWebSocket()
    other_websocket = FakeWebSocket()

    async def authorizer(
        actor: AuthIdentity, kind: str, resource_id: str, location_id: str | None
    ) -> bool:
        return location_id == "loc-1"

    async def run() -> None:
        for index, (identity, websocket) in enumerate(
            (
                (assigned_identity, assigned_websocket),
                (other_identity, other_websocket),
            )
        ):
            await manager.subscribe(
                websocket,
                identity,
                {
                    "requestId": f"dining-{index}",
                    "resource": {"kind": "service_requests", "id": "loc-1"},
                },
                authorizer=authorizer,
            )

        for event_type in ("table.assignment_changed", "service_request.created"):
            await manager.broadcast(
                EventEnvelope(
                    event_id=f"{event_type}-1",
                    event_type=event_type,
                    occurred_at=datetime.now(UTC),
                    resource=ResourceRef("table", "table-1", "loc-1"),
                    data={"recipientStaffId": "staff-1"},
                )
            )

        assert [event["eventType"] for event in assigned_websocket.messages] == [
            "table.assignment_changed",
            "service_request.created",
        ]
        assert other_websocket.messages == []

    asyncio.run(run())


def test_guest_order_events_token_only_subscribes_to_its_order(
    session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JWT_SECRET", "test-secret-with-at-least-32-bytes-for-guest-events")
    monkeypatch.setenv("JWT_ISSUER", "https://identity.example.test")
    monkeypatch.setenv("JWT_AUDIENCE", "restaurant-api")
    with session_factory.begin() as db:
        db.add(
            Order(
                id="order-1",
                guest_reference="private-guest-token",
                location_id="loc-1",
                items=[OrderItem(menu_item_id="item-1", item_name="Test item")],
            )
        )

    app = create_app(
        authorize_subscription=build_subscription_authorizer(session_factory),
        event_runtime_enabled=False,
    )

    def override_get_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        path = "/api/v1/orders/order-1/tracking/events-token"
        assert client.post(path).status_code == 403
        response = client.post(path, headers={"X-Order-Access-Token": "private-guest-token"})
        assert response.status_code == 200
        token = response.json()["accessToken"]
        assert client.get(
            "/api/v1/staff/queue?locationId=loc-1",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code == 401
        with client.websocket_connect(f"/api/v1/events?token={token}") as websocket:
            for kind, resource_id, expected in (
                ("order", "order-2", "error"),
                ("staff_queue", "loc-1", "error"),
                ("order", "order-1", "subscribed"),
            ):
                websocket.send_json(
                    {
                        "type": "subscribe",
                        "requestId": f"request-{resource_id}",
                        "resource": {"kind": kind, "id": resource_id},
                    }
                )
                assert websocket.receive_json()["type"] == expected


def test_websocket_endpoint_authenticates_and_accepts_authorized_subscription(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "test-secret-with-at-least-64-bytes-long-for-event-tests"
    monkeypatch.setenv("JWT_SECRET", secret)
    monkeypatch.setenv("JWT_ISSUER", "https://identity.example.test")
    monkeypatch.setenv("JWT_AUDIENCE", "restaurant-api")
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": "customer-1",
            "iss": "https://identity.example.test",
            "aud": "restaurant-api",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        secret,
        algorithm="HS256",
    )

    async def authorize(
        identity: AuthIdentity,
        resource_kind: str,
        resource_id: str,
        location_id: str | None,
    ) -> bool:
        return identity.subject == "customer-1" and resource_id == "order-1"

    app = create_app(authorize_subscription=authorize, event_runtime_enabled=False)
    with (
        TestClient(app) as client,
        client.websocket_connect(f"/api/v1/events?token={token}") as websocket,
    ):
        websocket.send_json(
            {
                "type": "subscribe",
                "requestId": "request-1",
                "resource": {"kind": "order", "id": "order-1"},
            }
        )
        response = websocket.receive_json()
        assert response["type"] == "subscribed"
        subscription_id = response["subscriptionId"]

        websocket.send_json(
            {
                "type": "unsubscribe",
                "requestId": "request-2",
                "subscriptionId": subscription_id,
            }
        )
        assert websocket.receive_json()["type"] == "unsubscribed"
