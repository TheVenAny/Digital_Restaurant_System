from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.common import ensure_utc, generate_opaque_id, utcnow

if TYPE_CHECKING:
    from app.domain.dining.service_requests import ServiceRequest

TableSessionStatus = Literal["active", "ended", "cancelled"]
TableAssignmentStatus = Literal["assigned", "released"]


class DiningTable(Base):
    """A restaurant table with a live dining session and optional service assignment."""

    __tablename__ = "dining_tables"
    __table_args__ = (
        CheckConstraint(
            "location_id IS NOT NULL AND length(trim(location_id)) > 0",
            name="ck_dining_tables_location_present",
        ),
        CheckConstraint(
            "length(trim(table_label)) > 0",
            name="ck_dining_tables_label_present",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    location_id: Mapped[str] = mapped_column(String(128), nullable=False)
    table_label: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    sessions: Mapped[list["DiningTableSession"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
    )
    assignments: Mapped[list["TableAssignment"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
    )
    service_requests: Mapped[list["ServiceRequest"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        location_id: str | None = None,
        table_label: str | None = None,
        active: bool = True,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("tbl_")
        self.location_id = str(location_id or "").strip()
        self.table_label = str(table_label or "").strip()
        self.active = bool(active)
        self.created_at = ensure_utc(created_at or utcnow())
        self.updated_at = ensure_utc(updated_at or self.created_at)
        self.validate()

    def validate(self) -> None:
        if not self.location_id:
            raise ValueError("Dining table must belong to a valid restaurant location.")
        if not self.table_label:
            raise ValueError("Dining table label is required.")

    @property
    def current_session(self) -> "DiningTableSession | None":
        for session in reversed(self.sessions):
            if session.is_active():
                return session
        return None

    def is_active(self) -> bool:
        return bool(self.active)


class DiningTableSession(Base):
    """Represents a customer dining session at a table."""

    __tablename__ = "table_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active','ended','cancelled')",
            name="ck_table_sessions_status",
        ),
        CheckConstraint(
            "table_id IS NOT NULL AND length(trim(table_id)) > 0",
            name="ck_table_sessions_table_present",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    table_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("dining_tables.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    guest_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    table: Mapped[DiningTable] = relationship(back_populates="sessions")

    def __init__(
        self,
        *,
        id: str | None = None,
        table_id: str | None = None,
        status: TableSessionStatus = "active",
        guest_count: int | None = None,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("sess_")
        self.table_id = str(table_id or "").strip()
        self.status = status
        self.guest_count = guest_count
        self.started_at = ensure_utc(started_at or utcnow())
        self.ended_at = ensure_utc(ended_at) if ended_at is not None else None
        self.created_at = ensure_utc(created_at or self.started_at)
        self.updated_at = ensure_utc(updated_at or self.created_at)
        self.validate()

    def validate(self) -> None:
        if not self.table_id:
            raise ValueError("Table session must reference a dining table.")
        if self.guest_count is not None and self.guest_count <= 0:
            raise ValueError("Guest count must be positive when provided.")
        if self.status not in {"active", "ended", "cancelled"}:
            raise ValueError("Unknown table session status.")
        if self.ended_at is not None and ensure_utc(self.ended_at) < ensure_utc(self.started_at):
            raise ValueError("A session cannot end before it starts.")

    def is_active(self) -> bool:
        return self.status == "active" and self.ended_at is None

    def close(self, *, ended_at: datetime | None = None) -> None:
        self.ended_at = ensure_utc(ended_at or utcnow())
        self.status = "ended"
        self.updated_at = self.ended_at


class TableAssignment(Base):
    """Service assignment for a table, scoped to an active staff assignment window."""

    __tablename__ = "table_assignments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('assigned','released')",
            name="ck_table_assignments_status",
        ),
        CheckConstraint(
            "staff_member_id IS NOT NULL AND length(trim(staff_member_id)) > 0",
            name="ck_table_assignments_staff_present",
        ),
        CheckConstraint(
            "table_id IS NOT NULL AND length(trim(table_id)) > 0",
            name="ck_table_assignments_table_present",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    table_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("dining_tables.id"), nullable=False
    )
    staff_member_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="assigned")
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    table: Mapped[DiningTable] = relationship(back_populates="assignments")

    def __init__(
        self,
        *,
        id: str | None = None,
        table_id: str | None = None,
        staff_member_id: str | None = None,
        status: TableAssignmentStatus = "assigned",
        assigned_at: datetime | None = None,
        released_at: datetime | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.id = id or generate_opaque_id("assn_")
        self.table_id = str(table_id or "").strip()
        self.staff_member_id = str(staff_member_id or "").strip()
        self.status = status
        self.assigned_at = ensure_utc(assigned_at or utcnow())
        self.released_at = ensure_utc(released_at) if released_at is not None else None
        self.created_at = ensure_utc(created_at or self.assigned_at)
        self.updated_at = ensure_utc(updated_at or self.created_at)
        self.validate()

    def validate(self) -> None:
        if not self.table_id:
            raise ValueError("Table assignment must reference a dining table.")
        if not self.staff_member_id:
            raise ValueError("Staff member assignment is required.")
        if self.status not in {"assigned", "released"}:
            raise ValueError("Unknown table assignment status.")
        if self.released_at is not None and ensure_utc(self.released_at) < ensure_utc(self.assigned_at):
            raise ValueError("A released assignment cannot end before it starts.")

    def is_active(self, *, at: datetime | None = None) -> bool:
        current = ensure_utc(at or utcnow())
        assigned_at = ensure_utc(self.assigned_at)
        released_at = ensure_utc(self.released_at) if self.released_at is not None else None
        if self.status != "assigned":
            return False
        if released_at is not None and current >= released_at:
            return False
        return current >= assigned_at

    def release(self, *, released_at: datetime | None = None) -> None:
        self.released_at = ensure_utc(released_at or utcnow())
        self.status = "released"
        self.updated_at = self.released_at


def require_active_table_session(
    table: DiningTable | None,
    session: DiningTableSession | None,
    *,
    check_assignment: bool = False,
    assignment: TableAssignment | None = None,
) -> None:
    """Raise when a dining action requires an active table and an open session."""
    if table is None or not table.is_active():
        raise ValueError("This table is not active.")
    if session is None or not session.is_active():
        raise ValueError("An active table session is required.")
    if check_assignment:
        if assignment is None or not assignment.is_active():
            raise ValueError("A service assignment is required before digital table actions.")


TableSession = DiningTableSession
DiningTableAssignment = TableAssignment

__all__ = [
    "DiningTable",
    "DiningTableSession",
    "DiningTableAssignment",
    "TableAssignment",
    "TableSession",
    "TableAssignmentStatus",
    "TableSessionStatus",
    "require_active_table_session",
]
