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
from app.domain.orders.models import (
    MEAL_PREP_STEPS,
    MealPrepStep,
    Order,
    OrderItem,
    Payment,
)
from app.main import create_app
from app.services.meal_tracking import (
    serialize_meal_prep,
    start_meal_prep_tracking,
    step_durations_for_menu_item,
)

GUEST_TOKEN = "guest-tracking-token-456"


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


def _build_order(order_id: str = "ord_meal_1") -> Order:
    return Order(
        id=order_id,
        guest_reference=GUEST_TOKEN,
        location_id="loc_1",
        status="pending_payment",
        subtotal_minor=3000,
        total_minor=3000,
        currency="USD",
        items=[
            OrderItem(
                menu_item_id="item_pizza",
                item_name="Garden Pizza",
                item_price_minor=1500,
                quantity=1,
                line_total_minor=1500,
            ),
            OrderItem(
                menu_item_id="item_burger",
                item_name="Smash Burger",
                item_price_minor=1500,
                quantity=1,
                line_total_minor=1500,
            ),
        ],
    )


def test_step_durations_are_deterministic_and_unique_per_meal() -> None:
    pizza = step_durations_for_menu_item("item_pizza")
    burger = step_durations_for_menu_item("item_burger")

    assert pizza == step_durations_for_menu_item("item_pizza")
    assert pizza != burger
    assert len(pizza) == len(MEAL_PREP_STEPS) == 4
    assert all(minutes > 0 for minutes in pizza + burger)


def test_start_meal_prep_tracking_schedules_four_chained_steps(
    session_factory: sessionmaker[Session],
) -> None:
    started_at = utcnow()
    with session_factory.begin() as db:
        order = _build_order()
        db.add(order)
        db.flush()

        created = start_meal_prep_tracking(db, order, started_at=started_at)

        assert len(created) == 2 * len(MEAL_PREP_STEPS)
        for item in order.items:
            durations = step_durations_for_menu_item(item.menu_item_id)
            steps = sorted(item.prep_steps, key=lambda step: step.sequence)
            assert [step.step_name for step in steps] == list(MEAL_PREP_STEPS)
            cursor = started_at
            for step, minutes in zip(steps, durations):
                assert step.estimated_minutes == minutes
                assert step.started_at == cursor
                cursor += timedelta(minutes=minutes)
                assert step.estimated_completion_at == cursor

        longest = max(
            sum(step_durations_for_menu_item(item.menu_item_id))
            for item in order.items
        )
        assert order.estimate_minutes == longest
        assert order.confirmed_fulfillment_at == started_at + timedelta(minutes=longest)

        # Idempotent: re-running does not duplicate steps.
        assert start_meal_prep_tracking(db, order, started_at=started_at) == []

    with session_factory() as db:
        persisted = db.scalars(select(MealPrepStep)).all()
        assert len(persisted) == 2 * len(MEAL_PREP_STEPS)


def test_serialize_meal_prep_progresses_steps_over_time(
    session_factory: sessionmaker[Session],
) -> None:
    started_at = utcnow()
    with session_factory.begin() as db:
        order = _build_order()
        db.add(order)
        db.flush()
        start_meal_prep_tracking(db, order, started_at=started_at)

        item = order.items[0]
        durations = step_durations_for_menu_item(item.menu_item_id)

        before_start = serialize_meal_prep(
            item, order_status="pending_payment", at=started_at
        )
        assert before_start["prepStatus"] == "pending"
        assert all(step["status"] == "pending" for step in before_start["prepSteps"])

        first_step = serialize_meal_prep(item, order_status="preparing", at=started_at)
        assert first_step["prepStatus"] == "in_progress"
        assert first_step["prepSteps"][0]["status"] == "in_progress"
        assert first_step["prepSteps"][1]["status"] == "pending"

        mid_second = serialize_meal_prep(
            item,
            order_status="preparing",
            at=started_at + timedelta(minutes=durations[0], seconds=30),
        )
        assert mid_second["prepSteps"][0]["status"] == "completed"
        assert mid_second["prepSteps"][1]["status"] == "in_progress"

        done = serialize_meal_prep(
            item,
            order_status="preparing",
            at=started_at + timedelta(minutes=sum(durations)),
        )
        assert done["prepStatus"] == "completed"
        assert all(step["status"] == "completed" for step in done["prepSteps"])

        ready = serialize_meal_prep(item, order_status="ready_for_pickup", at=started_at)
        assert ready["prepStatus"] == "completed"


def test_paid_order_exposes_meal_prep_tracking_in_api(
    client: TestClient,
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as db:
        order = _build_order("ord_meal_api")
        db.add(order)
        db.add(
            Payment(
                order_id=order.id,
                provider="stripe",
                provider_payment_reference="checkout_ord_meal_api",
                amount_minor=3000,
                currency="USD",
                status="requires_action",
            )
        )

    paid = client.post(
        "/api/v1/orders/ord_meal_api/payment/simulate",
        json={"outcome": "paid"},
        headers={"X-Order-Access-Token": GUEST_TOKEN},
    )
    assert paid.status_code == 200

    response = client.get("/api/v1/orders/ord_meal_api")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["estimateMinutes"] is not None
    assert body["estimatedFulfillmentAt"] is not None
    for item in body["items"]:
        steps = item["prepSteps"]
        assert [step["step"] for step in steps] == list(MEAL_PREP_STEPS)
        assert all(step["estimatedMinutes"] > 0 for step in steps)
        assert all(step["estimatedCompletionAt"] for step in steps)
        assert item["prepStatus"] in {"pending", "in_progress", "completed"}
    durations = {
        item["menuItemId"]: [step["estimatedMinutes"] for step in item["prepSteps"]]
        for item in body["items"]
    }
    assert durations["item_pizza"] != durations["item_burger"]
