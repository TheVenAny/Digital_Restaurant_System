from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import JwtSettings
from app.domain.common import ensure_utc, utcnow
from app.domain.orders.models import Order
from app.domain.orders.notifications import OrderNotificationConsent, OrderNotificationJob

STATUS_MESSAGES = {
    "accepted": "has been accepted",
    "preparing": "is being prepared",
    "ready_for_pickup": "is ready for pickup",
    "out_for_delivery": "is out for delivery",
    "fulfilled": "has been fulfilled",
    "cancelled": "has been cancelled",
}
VERIFICATION_EVENT = "verify_destination"
VERIFICATION_LIFETIME = timedelta(hours=24)
_EMAIL = re.compile(r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+")
_PHONE = re.compile(r"\+[1-9][0-9]{7,14}")


class OrderNotificationSelection(BaseModel):
    channels: set[Literal["email", "text"]]
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=32)


def notification_destinations(
    selection: OrderNotificationSelection,
    existing: dict[str, str] | None = None,
) -> dict[str, str]:
    saved = existing or {}
    destinations = {}
    for channel in sorted(selection.channels):
        if channel == "email":
            email = (selection.email or saved.get(channel) or "").strip()
            if not _EMAIL.fullmatch(email):
                raise ValueError("Enter a valid email address for email updates.")
            destinations[channel] = email
        else:
            phone = re.sub(r"[ ()-]", "", selection.phone or saved.get(channel) or "")
            if not _PHONE.fullmatch(phone):
                raise ValueError("Enter a phone number with country code, such as +12025550123.")
            destinations[channel] = phone
    return destinations


def set_order_notifications(
    db: Session, order: Order, selection: OrderNotificationSelection
) -> None:
    consents = {
        consent.channel: consent
        for consent in db.scalars(select(OrderNotificationConsent).where(
            OrderNotificationConsent.order_id == order.id
        ))
    }
    destinations = notification_destinations(
        selection, {channel: consent.destination for channel, consent in consents.items()}
    )
    for channel, consent in consents.items():
        if channel not in destinations:
            db.delete(consent)

    active = []
    for channel, destination in destinations.items():
        consent = consents.get(channel)
        if consent is None:
            consent = OrderNotificationConsent(
                id=secrets.token_hex(16), order_id=order.id, channel=channel,
                destination=destination,
            )
            db.add(consent)
        elif consent.destination != destination:
            consent.id = secrets.token_hex(16)
            consent.destination = destination
            consent.verified_at = None
        active.append(consent)

    enqueue_order_notifications(db, order, order.status, consents=active)


def enqueue_order_notifications(
    db: Session,
    order: Order,
    status: str,
    *,
    consents: list[OrderNotificationConsent] | None = None,
) -> None:
    if status not in STATUS_MESSAGES:
        return
    if consents is None:
        consents = list(db.scalars(select(OrderNotificationConsent).where(
            OrderNotificationConsent.order_id == order.id
        )))
    if not consents:
        return

    existing = {
        (consent_id, event_type)
        for consent_id, event_type in db.execute(
            select(OrderNotificationJob.consent_id, OrderNotificationJob.event_type).where(
                OrderNotificationJob.order_id == order.id
            )
        )
    }
    existing.update(
        (job.consent_id, job.event_type)
        for job in db.new if isinstance(job, OrderNotificationJob) and job.order_id == order.id
    )
    now = utcnow()
    for consent in consents:
        if consent.verified_at is None and status == "cancelled":
            continue
        event_type = status if consent.verified_at is not None else VERIFICATION_EVENT
        if (consent.id, event_type) not in existing:
            db.add(OrderNotificationJob(
                id=secrets.token_hex(16),
                order_id=order.id,
                channel=consent.channel,
                consent_id=consent.id,
                event_type=event_type,
                created_at=now,
                next_attempt_at=now,
            ))
            existing.add((consent.id, event_type))


def notification_verification_token(consent_id: str) -> str:
    secret = JwtSettings.from_environment().secret.encode()
    signature = hmac.new(secret, f"order-notification:{consent_id}".encode(), hashlib.sha256)
    return f"{consent_id}.{signature.hexdigest()}"


def verify_order_notification(db: Session, token: str, *, now: datetime | None = None) -> bool:
    if not re.fullmatch(r"[0-9a-f]{32}\.[0-9a-f]{64}", token):
        return False
    consent_id = token.split(".", 1)[0]
    if not hmac.compare_digest(token, notification_verification_token(consent_id)):
        return False
    consent = db.get(OrderNotificationConsent, consent_id)
    if consent is None:
        return False
    order = db.get(Order, consent.order_id, with_for_update=True)
    if order is None:
        return False

    # Recheck consent after acquiring the same order lock used for opt-out and delivery.
    consent = db.get(OrderNotificationConsent, consent_id, populate_existing=True)
    if consent is None:
        return False
    job = db.scalar(select(OrderNotificationJob).where(
        OrderNotificationJob.consent_id == consent_id,
        OrderNotificationJob.event_type == VERIFICATION_EVENT,
    ))
    at = ensure_utc(now or utcnow())
    if job is None or at - ensure_utc(job.created_at) > VERIFICATION_LIFETIME:
        return False
    if consent.verified_at is None:
        consent.verified_at = at
        enqueue_order_notifications(db, order, order.status, consents=[consent])
    return True
