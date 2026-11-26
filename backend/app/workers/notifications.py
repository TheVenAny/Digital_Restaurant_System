from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Iterable
from urllib.parse import urlsplit

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session, aliased, sessionmaker

from app.domain.common import ensure_utc, utcnow
from app.domain.orders.models import Order
from app.domain.orders.notifications import OrderNotificationConsent, OrderNotificationJob
from app.integrations.messaging import DeliveryRecord, InMemoryMessagingAdapter, MessageRequest, MessagingAdapter, normalize_channel
from app.services.order_notifications import (
    STATUS_MESSAGES,
    VERIFICATION_EVENT,
    VERIFICATION_LIFETIME,
    notification_verification_token,
)

VALID_CHANNELS = frozenset({"email", "text"})


@dataclass(frozen=True, slots=True)
class NotificationPreference:
    """Customer consent and routing information for one order event."""

    order_id: str
    channel: str
    destination: str
    consented: bool = True
    enabled: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def normalized_channel(self) -> str:
        return normalize_channel(self.channel)

    def can_send(self) -> bool:
        return self.enabled and self.consented and bool(self.destination)


@dataclass(frozen=True, slots=True)
class NotificationRequest:
    """Structured job item for a due message."""

    order_id: str
    event_type: str
    channel: str
    destination: str
    subject: str
    body: str
    dedupe_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def normalized_channel(self) -> str:
        return normalize_channel(self.channel)

    def to_message(self) -> MessageRequest:
        payload = dict(self.metadata)
        payload["event_type"] = self.event_type
        return MessageRequest(
            channel=self.normalized_channel,
            destination=self.destination,
            subject=self.subject,
            body=self.body,
            order_id=self.order_id,
            dedupe_key=self.dedupe_key or f"{self.order_id}:{self.event_type}:{self.normalized_channel}",
            metadata=payload,
        )


def build_notification_request(
    *,
    order_id: str,
    event_type: str,
    preference: NotificationPreference,
    subject: str,
    body: str,
    metadata: dict[str, Any] | None = None,
) -> NotificationRequest | None:
    if not preference.can_send():
        return None
    channel = preference.normalized_channel
    if channel not in VALID_CHANNELS:
        return None
    request = NotificationRequest(
        order_id=order_id,
        event_type=event_type,
        channel=channel,
        destination=preference.destination,
        subject=subject,
        body=body,
        dedupe_key=f"{order_id}:{event_type}:{channel}",
        metadata=dict(metadata or {}),
    )
    return request


def dispatch_notification(
    request: NotificationRequest,
    *,
    adapter: MessagingAdapter | None = None,
) -> DeliveryRecord:
    adapter = adapter or InMemoryMessagingAdapter()
    return adapter.send(request.to_message())


def process_due_notifications(
    requests: Iterable[NotificationRequest],
    *,
    adapter: MessagingAdapter | None = None,
    max_attempts: int = 3,
) -> list[DeliveryRecord]:
    adapter = adapter or InMemoryMessagingAdapter()
    deliveries: list[DeliveryRecord] = []
    for request in requests:
        channel = normalize_channel(request.normalized_channel)
        if channel not in VALID_CHANNELS:
            deliveries.append(
                DeliveryRecord(
                    id=f"msg_skip_{request.order_id}_{channel}",
                    order_id=request.order_id,
                    event_type=request.event_type,
                    channel=channel,
                    destination=request.destination,
                    status="skipped",
                    attempts=0,
                    dedupe_key=request.dedupe_key or f"{request.order_id}:{request.event_type}:{channel}",
                    metadata={"reason": "unsupported_channel"},
                )
            )
            continue

        delivery = adapter.send(request.to_message())
        if delivery.status == "failed" and delivery.attempts < max_attempts:
            delivery.attempts += 1
        deliveries.append(delivery)
    return deliveries


def process_order_notification_jobs(
    sessions: sessionmaker[Session],
    adapter: MessagingAdapter,
    *,
    public_api_base: str,
    now: datetime | None = None,
) -> int:
    """Send each due delivery once per provider idempotency key."""
    at = ensure_utc(now or utcnow())
    previous = aliased(OrderNotificationJob)
    earlier_pending = exists().where(
        previous.consent_id == OrderNotificationJob.consent_id,
        previous.status == "pending",
        or_(
            previous.created_at < OrderNotificationJob.created_at,
            and_(previous.created_at == OrderNotificationJob.created_at, previous.id < OrderNotificationJob.id),
        ),
    )
    with sessions() as db:
        due = db.execute(select(OrderNotificationJob.id, OrderNotificationJob.order_id).where(
            OrderNotificationJob.status == "pending",
            OrderNotificationJob.next_attempt_at <= at,
            ~earlier_pending,
        ).order_by(OrderNotificationJob.next_attempt_at, OrderNotificationJob.id).limit(25)).all()

    sent = 0
    for job_id, order_id in due:
        with sessions.begin() as db:
            # Lock the order before reading consent, as the preference and status routes do.
            order = db.scalar(select(Order).where(Order.id == order_id).with_for_update(skip_locked=True))
            if order is None:
                continue
            job = db.get_one(OrderNotificationJob, job_id)
            if job.status != "pending" or ensure_utc(job.next_attempt_at) > at:
                continue
            consent = db.get(OrderNotificationConsent, job.consent_id)
            is_verification = job.event_type == VERIFICATION_EVENT
            required_verified = not is_verification
            if (
                consent is None
                or (consent.verified_at is not None) != required_verified
                or (is_verification and at - ensure_utc(job.created_at) > VERIFICATION_LIFETIME)
            ):
                job.status = "skipped"
                continue

            if is_verification:
                token = notification_verification_token(consent.id)
                link = f"{public_api_base}/orders/notifications/verify#{token}"
                subject = "Confirm your restaurant order updates"
                body = f"Confirm that you want updates for order {order.id[-6:]}: {link}"
            else:
                subject = "Restaurant order update"
                body = f"Order {order.id[-6:]} {STATUS_MESSAGES[job.event_type]}."

            delivery = dispatch_notification(NotificationRequest(
                order_id=order.id,
                event_type=job.event_type,
                channel=consent.channel,
                destination=consent.destination,
                subject=subject,
                body=body,
                dedupe_key=f"restaurant-order-{job.id}",
            ), adapter=adapter)
            job.attempts += 1
            job.last_error = None if delivery.status == "sent" else delivery.last_error or "retryable"
            if delivery.status == "sent":
                job.status = "sent"
                job.sent_at = delivery.sent_at or at
                job.provider_reference = delivery.provider_reference
                sent += 1
            elif delivery.last_error == "rejected" or job.attempts >= 5:
                job.status = "failed"
            else:
                job.next_attempt_at = at + timedelta(seconds=30 * 2 ** (job.attempts - 1))
    return sent


def validate_messaging_endpoint(url: str, *, app_env: str) -> str:
    parsed = urlsplit(url)
    schemes = {"http", "https"} if app_env in {"development", "test"} else {"https"}
    if (
        parsed.scheme not in schemes
        or not parsed.hostname
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Messaging endpoints require an absolute URL, with HTTPS outside development.")
    return url.rstrip("/")

__all__ = [
    "NotificationPreference",
    "NotificationRequest",
    "VALID_CHANNELS",
    "build_notification_request",
    "dispatch_notification",
    "process_due_notifications",
]
