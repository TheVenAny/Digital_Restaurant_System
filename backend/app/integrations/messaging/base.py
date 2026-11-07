from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4

from app.domain.common import utcnow


@dataclass(frozen=True, slots=True)
class MessageRequest:
    """Minimal representation of an outbound customer-visible message."""

    channel: str
    destination: str
    subject: str
    body: str
    order_id: str | None = None
    dedupe_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def canonical_key(self) -> str:
        key = self.dedupe_key or self.metadata.get("dedupe_key")
        if key:
            return str(key)
        return f"{self.order_id or 'unknown'}:{normalize_channel(self.channel)}:{self.subject}"


@dataclass(slots=True)
class DeliveryRecord:
    """Persisted outcome for a message send attempt."""

    id: str
    order_id: str | None
    event_type: str
    channel: str
    destination: str
    status: str = "pending"
    provider_reference: str | None = None
    attempts: int = 0
    last_error: str | None = None
    sent_at: datetime | None = None
    dedupe_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def mark_sent(self, *, provider_reference: str | None = None) -> None:
        self.status = "sent"
        self.provider_reference = provider_reference
        self.sent_at = utcnow()
        self.last_error = None

    def mark_failed(self, *, error: str | None = None) -> None:
        self.status = "failed"
        self.last_error = error
        self.attempts = max(self.attempts, 1)


class MessagingAdapter(ABC):
    """Provider abstraction for email and text notifications."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def send(self, message: MessageRequest) -> DeliveryRecord:
        raise NotImplementedError

    def _default_provider_reference(self, *, channel: str) -> str:
        return f"{self.provider_name}:{channel}:{uuid4().hex[:12]}"


class InMemoryMessagingAdapter(MessagingAdapter):
    """Simple in-memory adapter used for local tests and workers."""

    def __init__(self, *, provider_name: str = "in_memory") -> None:
        self._provider_name = provider_name
        self.sent: dict[str, DeliveryRecord] = {}

    @property
    def provider_name(self) -> str:
        return self._provider_name

    def send(self, message: MessageRequest) -> DeliveryRecord:
        channel = normalize_channel(message.channel)
        dedupe_key = message.canonical_key()
        existing = self.sent.get(dedupe_key)
        if existing is not None:
            return existing

        delivery = DeliveryRecord(
            id=f"msg_{uuid4().hex[:12]}",
            order_id=message.order_id,
            event_type=str(message.metadata.get("event_type") or "order_notification"),
            channel=channel,
            destination=message.destination,
            status="sent",
            provider_reference=self._default_provider_reference(channel=channel),
            attempts=1,
            dedupe_key=dedupe_key,
            metadata=dict(message.metadata),
        )
        delivery.mark_sent(provider_reference=delivery.provider_reference)
        self.sent[dedupe_key] = delivery
        return delivery


def normalize_channel(channel: str | None) -> str:
    normalized = (channel or "").strip().lower()
    if normalized in {"email", "text", "sms"}:
        return "text" if normalized == "sms" else normalized
    raise ValueError(f"Unsupported notification channel: {channel!r}")


__all__ = [
    "DeliveryRecord",
    "InMemoryMessagingAdapter",
    "MessageRequest",
    "MessagingAdapter",
    "normalize_channel",
]
