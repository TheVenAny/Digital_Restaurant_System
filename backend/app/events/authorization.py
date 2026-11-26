"""Database-backed authorization for private event subscriptions."""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256

from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity
from app.db.session import SessionLocal
from app.domain.orders.models import Order
from app.domain.staff import StaffAccount, get_location_grant

_LOCATION_SCOPED_KINDS = frozenset({"staff_queue", "service_requests", "location_operations"})


def build_subscription_authorizer(
    session_factory: Callable[[], Session] = SessionLocal,
) -> Callable[[AuthIdentity, str, str, str | None], bool]:
    """Build an authorizer that re-reads ownership and active grants per check."""

    def authorize(
        identity: AuthIdentity,
        resource_kind: str,
        resource_id: str,
        location_id: str | None,
    ) -> bool:
        with session_factory() as session:
            if resource_kind == "order":
                order = session.get(Order, resource_id)
                if order is None:
                    return False
                if location_id is not None and location_id != order.location_id:
                    return False
                if identity.claims.get("scope") == "order_events":
                    return (
                        identity.subject == order.id
                        and bool(order.guest_reference)
                        and identity.claims.get("guest_token_hash")
                        == sha256(order.guest_reference.encode()).hexdigest()
                    )
                if identity.subject in {order.customer_id, order.guest_reference}:
                    return True
                return _has_active_location_grant(session, identity.subject, order.location_id)

            if resource_kind in _LOCATION_SCOPED_KINDS:
                if identity.claims.get("scope") == "order_events":
                    return False
                if location_id is None or resource_id != location_id:
                    return False
                return _has_active_location_grant(session, identity.subject, location_id)

            return False

    return authorize


def _has_active_location_grant(session: Session, subject: str, location_id: str) -> bool:
    account = session.get(StaffAccount, subject)
    return bool(
        account is not None
        and account.is_active
        and get_location_grant(session, subject, location_id) is not None
    )


authorize_subscription = build_subscription_authorizer()

__all__ = ["authorize_subscription", "build_subscription_authorizer"]
