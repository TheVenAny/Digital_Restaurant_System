from __future__ import annotations

from sqlalchemy.orm import Session

from app.auth.authorization import AuthorizationBackend, LocationGrant
from .models import get_location_grant


class DbAuthorizationBackend:
    """SQLAlchemy-backed authorization provider for active staff location grants."""

    def __init__(self, session: Session) -> None:
        self.session = session

    async def get_location_grant(
        self, subject: str, location_id: str
    ) -> LocationGrant | None:
        return get_location_grant(self.session, subject, location_id)


__all__ = ["AuthorizationBackend", "DbAuthorizationBackend", "LocationGrant"]
