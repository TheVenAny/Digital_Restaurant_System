from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.common import ensure_utc, generate_opaque_id, utcnow

ServiceRequestType = Literal["server", "bill", "other"]
ServiceRequestStatus = Literal["open", "claimed", "handled", "cancelled"]


class ServiceRequest(Base):
    """An assistance request made by a guest at an active table."""

    __tablename__ = "service_requests"
    __table_args__ = (
        CheckConstraint(
            "table_id IS NOT NULL AND length(trim(table_id)) > 0",
            name="ck_service_requests_table_present",
        ),
        CheckConstraint(
            "request_type IN ('server','bill','other')",
            name="ck_service_requests_type",
        ),
        CheckConstraint(
            "status IN ('open','claimed','handled','cancelled')",
            name="ck_service_requests_status",
        ),
        CheckConstraint(
            "note IS NULL OR length(note) <= 500",
            name="ck_service_requests_note_length",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    table_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("dining_tables.id"), nullable=False
    )
    request_type: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    staff_member_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    table: Mapped["DiningTable"] = relationship(back_populates="service_requests")

    def __init__(
        self,
        *,
        id: str | None = None,
        table_id: str | None = None,
        request_type: ServiceRequestType | str = "server",
        note: str | None = None,
        status: ServiceRequestStatus | str = "open",
        staff_member_id: str | None = None,
        created_at: datetime | None = None,
        claimed_at: datetime | None = None,
        handled_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("svc_")
        self.table_id = str(table_id or "").strip()
        self.request_type = str(request_type or "server").strip()
        self.note = note.strip() if note is not None and note.strip() else None
        self.status = status
        self.staff_member_id = str(staff_member_id).strip() if staff_member_id else None
        self.created_at = ensure_utc(created_at or utcnow())
        self.claimed_at = ensure_utc(claimed_at) if claimed_at is not None else None
        self.handled_at = ensure_utc(handled_at) if handled_at is not None else None
        self.updated_at = ensure_utc(updated_at or self.created_at)
        self.validate()

    def validate(self) -> None:
        if not self.table_id:
            raise ValueError("A service request must reference an active dining table.")
        if self.request_type not in {"server", "bill", "other"}:
            raise ValueError("Service request type must be one of: server, bill, other.")
        if self.status not in {"open", "claimed", "handled", "cancelled"}:
            raise ValueError("Unknown service request status.")
        if self.note is not None and len(self.note) > 500:
            raise ValueError("Service request notes must be 500 characters or fewer.")
        if self.claimed_at is not None and ensure_utc(self.claimed_at) < ensure_utc(self.created_at):
            raise ValueError("A service request cannot be claimed before it is created.")
        if self.handled_at is not None and ensure_utc(self.handled_at) < ensure_utc(self.created_at):
            raise ValueError("A service request cannot be handled before it is created.")

    def claim(self, *, staff_member_id: str, claimed_at: datetime | None = None) -> None:
        if self.status == "handled":
            raise ValueError("A handled request cannot be claimed again.")
        self.staff_member_id = str(staff_member_id or "").strip() or None
        self.claimed_at = ensure_utc(claimed_at or utcnow())
        self.status = "claimed"
        self.updated_at = self.claimed_at

    def handle(self, *, handled_at: datetime | None = None) -> None:
        self.handled_at = ensure_utc(handled_at or utcnow())
        self.status = "handled"
        self.updated_at = self.handled_at


__all__ = [
    "ServiceRequest",
    "ServiceRequestStatus",
    "ServiceRequestType",
]
