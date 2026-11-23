from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, utc_isoformat, utcnow
from app.events.models import EventRecord, OutboxRecord

_SENSITIVE_EVENT_KEYS = frozenset(
    {
        "access_token",
        "address",
        "authorization",
        "authorization_header",
        "bearer_token",
        "billing_address",
        "card",
        "card_number",
        "client_secret",
        "contact_details",
        "credit_card",
        "cvv",
        "cvc",
        "debit_card",
        "delivery_address",
        "email",
        "full_address",
        "mobile",
        "pan",
        "password",
        "payment_method",
        "phone",
        "refresh_token",
        "security_code",
        "secret",
        "street_address",
        "tracking_token",
        "tracker_capability",
    }
)
_SENSITIVE_EVENT_KEYS_COMPACT = frozenset(key.replace("_", "") for key in _SENSITIVE_EVENT_KEYS)
_SENSITIVE_EVENT_KEY_SUFFIXES = (
    "email",
    "emailaddress",
    "phone",
    "phonenumber",
    "mobile",
    "address",
    "cardnumber",
    "creditcard",
    "debitcard",
    "cvv",
    "cvc",
    "token",
    "secret",
    "password",
)


def _validate_public_data(value: object) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            if not isinstance(key, str):
                raise TypeError("Event data keys must be strings.")
            normalized = re.sub(r"[^a-z0-9]", "", key.lower())
            if normalized in _SENSITIVE_EVENT_KEYS_COMPACT or normalized.endswith(
                _SENSITIVE_EVENT_KEY_SUFFIXES
            ):
                raise ValueError("Event data contains a prohibited sensitive field.")
            _validate_public_data(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            _validate_public_data(nested)


@dataclass(frozen=True, slots=True)
class ResourceRef:
    kind: str
    id: str
    location_id: str | None = None


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    event_id: str
    event_type: str
    occurred_at: datetime
    resource: ResourceRef
    data: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_public_data(self.data)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> EventEnvelope:
        resource = payload.get("resource")
        if not isinstance(resource, dict):
            raise TypeError("An event resource payload is required.")
        data = payload.get("data", {})
        if not isinstance(data, dict):
            raise TypeError("Event data must be an object.")
        occurred_at = datetime.fromisoformat(str(payload["occurredAt"]))
        location_id = resource.get("locationId")
        return cls(
            event_id=str(payload["eventId"]),
            event_type=str(payload["eventType"]),
            occurred_at=occurred_at,
            resource=ResourceRef(
                kind=str(resource["kind"]),
                id=str(resource["id"]),
                location_id=location_id if isinstance(location_id, str) else None,
            ),
            data=data,
        )

    def to_dict(self) -> dict[str, object]:
        resource: dict[str, str] = {"kind": self.resource.kind, "id": self.resource.id}
        if self.resource.location_id is not None:
            resource["locationId"] = self.resource.location_id
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "occurredAt": utc_isoformat(self.occurred_at),
            "resource": resource,
            "data": dict(self.data),
        }


class ReplayUnavailable(ValueError):
    """Raised when a replay cursor cannot be resolved for the requested resource."""


class EventStore:
    """Append events inside the caller's business transaction and replay from PostgreSQL."""

    def append(
        self,
        session: Session,
        event_type: str,
        resource_kind: str,
        resource_id: str,
        *,
        data: dict[str, object] | None = None,
        location_id: str | None = None,
        event_id: str | None = None,
        occurred_at: datetime | None = None,
    ) -> EventEnvelope:
        if not event_type or not event_type.strip():
            raise ValueError("An event type is required.")
        if not resource_kind or not resource_kind.strip():
            raise ValueError("A resource kind is required.")
        if not resource_id or not resource_id.strip():
            raise ValueError("A resource identifier is required.")

        if location_id is not None and (
            not isinstance(location_id, str) or not location_id.strip()
        ):
            raise ValueError("A location identifier must be non-empty when supplied.")

        envelope = EventEnvelope(
            event_id=event_id or uuid4().hex,
            event_type=event_type.strip(),
            occurred_at=ensure_utc(occurred_at),
            resource=ResourceRef(
                kind=resource_kind.strip(),
                id=resource_id.strip(),
                location_id=location_id.strip() if location_id else None,
            ),
            data=dict(data or {}),
        )
        session.add(
            EventRecord(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                resource_kind=envelope.resource.kind,
                resource_id=envelope.resource.id,
                location_id=envelope.resource.location_id,
                occurred_at=envelope.occurred_at,
                payload=envelope.to_dict(),
            )
        )
        session.add(
            OutboxRecord(
                id=f"outbox-{envelope.event_id}",
                event_id=envelope.event_id,
                status="pending",
                next_attempt_at=utcnow(),
            )
        )
        return envelope

    def replay(
        self,
        session: Session,
        *,
        resource_kind: str,
        resource_id: str,
        location_id: str | None = None,
        after_event_id: str | None = None,
        limit: int = 500,
    ) -> list[EventEnvelope]:
        if limit < 1 or limit > 500:
            raise ValueError("Replay limit must be between 1 and 500.")

        query = session.query(EventRecord)
        if resource_kind == "order":
            query = query.filter(
                EventRecord.resource_kind == "order",
                EventRecord.resource_id == resource_id,
            )
        else:
            query = query.filter(
                EventRecord.location_id == (location_id or resource_id),
                or_(
                    *(
                        EventRecord.event_type.like(f"{prefix}%")
                        for prefix in self._event_prefixes(resource_kind)
                    )
                ),
            )

        if after_event_id is not None:
            cursor = session.query(EventRecord).filter(
                EventRecord.event_id == after_event_id
            ).one_or_none()
            if cursor is None or not self._cursor_matches(
                cursor, resource_kind, resource_id, location_id
            ):
                raise ReplayUnavailable("The replay cursor is unavailable for this resource.")
            query = query.filter(EventRecord.sequence > cursor.sequence)

        records = query.order_by(EventRecord.sequence.asc()).limit(limit + 1).all()
        if len(records) > limit:
            raise ReplayUnavailable("The replay range is too large; refresh from REST.")
        return [EventEnvelope.from_payload(record.payload) for record in records]

    @staticmethod
    def _event_prefixes(resource_kind: str) -> tuple[str, ...]:
        prefixes = {
            "staff_queue": ("order.",),
            "service_requests": ("service_request.", "table.assignment_changed"),
            "location_operations": ("location.", "inventory.", "menu."),
        }
        try:
            return prefixes[resource_kind]
        except KeyError as exc:
            raise ValueError("Unsupported resource kind for replay.") from exc

    @classmethod
    def _cursor_matches(
        cls,
        cursor: EventRecord,
        resource_kind: str,
        resource_id: str,
        location_id: str | None,
    ) -> bool:
        if resource_kind == "order":
            return cursor.resource_kind == "order" and cursor.resource_id == resource_id
        return cursor.location_id == (location_id or resource_id) and cursor.event_type.startswith(
            cls._event_prefixes(resource_kind)
        )


DEFAULT_EVENT_STORE = EventStore()


__all__ = [
    "DEFAULT_EVENT_STORE",
    "EventEnvelope",
    "EventStore",
    "ReplayUnavailable",
    "ResourceRef",
]
