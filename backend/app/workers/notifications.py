from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable

from app.integrations.messaging import DeliveryRecord, InMemoryMessagingAdapter, MessageRequest, MessagingAdapter, normalize_channel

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


__all__ = [
    "NotificationPreference",
    "NotificationRequest",
    "VALID_CHANNELS",
    "build_notification_request",
    "dispatch_notification",
    "process_due_notifications",
]
