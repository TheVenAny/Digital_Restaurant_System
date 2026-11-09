from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, String, Table, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.auth.authorization import LocationGrant
from app.db.base import Base
from app.domain.common import utcnow

_PERMISSION_RE = re.compile(r"^[a-z0-9_.-]+$")

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", String(128), ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", String(128), ForeignKey("permissions.id"), primary_key=True),
)


class Permission(Base):
    __tablename__ = "permissions"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_permissions_name_present"),
        UniqueConstraint("name", name="uq_permissions_name"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    roles: Mapped[list["Role"]] = relationship(
        "Role",
        secondary=role_permissions,
        back_populates="permissions",
        lazy="selectin",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        self.id = str(id or name or "perm_" + utcnow().isoformat())
        self.name = _normalize_permission_name(name)
        self.description = description.strip() if isinstance(description, str) else description
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        self.validate()

    def validate(self) -> None:
        self.name = _normalize_permission_name(self.name)


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_roles_name_present"),
        UniqueConstraint("name", name="uq_roles_name"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    permissions: Mapped[list[Permission]] = relationship(
        "Permission",
        secondary=role_permissions,
        back_populates="roles",
        lazy="selectin",
    )
    staff_locations: Mapped[list["StaffLocation"]] = relationship(
        back_populates="role",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        permissions: list[str] | list[Permission] | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        self.id = str(id or name or "role_" + utcnow().isoformat())
        self.name = str(name or "").strip()
        self.description = description.strip() if isinstance(description, str) else description
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        self.permissions = _coerce_permissions(permissions)
        self.validate()

    @property
    def permission_names(self) -> frozenset[str]:
        return frozenset(
            _normalize_permission_name(permission.name if hasattr(permission, "name") else str(permission))
            for permission in self.permissions
        )

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Role name is required.")
        self.name = self.name.strip()
        self.permissions = _coerce_permissions(self.permissions)


class StaffAccount(Base):
    __tablename__ = "staff_accounts"
    __table_args__ = (
        CheckConstraint("status IN ('active','inactive','suspended')", name="ck_staff_accounts_status"),
        CheckConstraint(
            "length(trim(login_identifier)) > 0",
            name="ck_staff_accounts_login_identifier_present",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    login_identifier: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    credential_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    location_grants: Mapped[list["StaffLocation"]] = relationship(
        "StaffLocation",
        foreign_keys="StaffLocation.staff_account_id",
        back_populates="staff_account",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    issued_grants: Mapped[list["StaffLocation"]] = relationship(
        "StaffLocation",
        foreign_keys="StaffLocation.grantor_id",
        back_populates="grantor",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        login_identifier: str | None = None,
        display_name: str | None = None,
        credential_reference: str | None = None,
        status: str = "active",
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        self.id = str(id or login_identifier or "staff_" + utcnow().isoformat())
        self.login_identifier = str(login_identifier or "").strip()
        self.display_name = display_name.strip() if isinstance(display_name, str) else display_name
        self.credential_reference = (
            credential_reference.strip() if isinstance(credential_reference, str) else credential_reference
        )
        self.status = status
        self.created_at = created_at or utcnow()
        self.updated_at = updated_at or self.created_at
        self.validate()

    @property
    def is_active(self) -> bool:
        return self.status == "active"

    def validate(self) -> None:
        if not self.login_identifier or not self.login_identifier.strip():
            raise ValueError("Staff login identifier is required.")
        self.login_identifier = self.login_identifier.strip()
        if self.status not in {"active", "inactive", "suspended"}:
            raise ValueError("Staff status must be active, inactive, or suspended.")


class StaffLocation(Base):
    __tablename__ = "staff_locations"
    __table_args__ = (
        CheckConstraint("length(trim(location_id)) > 0", name="ck_staff_locations_location_present"),
        UniqueConstraint(
            "staff_account_id",
            "location_id",
            name="uq_staff_locations_account_location",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    staff_account_id: Mapped[str] = mapped_column(
        ForeignKey("staff_accounts.id"), nullable=False
    )
    location_id: Mapped[str] = mapped_column(String(128), nullable=False)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False)
    grantor_id: Mapped[str | None] = mapped_column(ForeignKey("staff_accounts.id"), nullable=True)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    staff_account: Mapped[StaffAccount] = relationship(
        "StaffAccount",
        foreign_keys=[staff_account_id],
        back_populates="location_grants",
        lazy="selectin",
    )
    role: Mapped[Role] = relationship(
        back_populates="staff_locations",
        lazy="selectin",
    )
    grantor: Mapped[StaffAccount | None] = relationship(
        "StaffAccount",
        foreign_keys=[grantor_id],
        back_populates="issued_grants",
        lazy="selectin",
    )

    def __init__(
        self,
        *,
        id: str | None = None,
        staff_account_id: str | None = None,
        location_id: str | None = None,
        role_id: str | None = None,
        grantor_id: str | None = None,
        granted_at: datetime | None = None,
        revoked_at: datetime | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        self.id = str(id or "grant_" + utcnow().isoformat())
        self.staff_account_id = str(staff_account_id or "")
        self.location_id = str(location_id or "").strip()
        self.role_id = str(role_id or "")
        self.grantor_id = grantor_id.strip() if isinstance(grantor_id, str) else grantor_id
        self.granted_at = granted_at or utcnow()
        self.revoked_at = revoked_at
        self.created_at = created_at or self.granted_at
        self.updated_at = updated_at or self.created_at
        self.validate()

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def revoke(self, *, at: datetime | None = None) -> None:
        self.revoked_at = at or utcnow()
        self.updated_at = self.revoked_at

    def validate(self) -> None:
        if not self.staff_account_id or not self.staff_account_id.strip():
            raise ValueError("Staff account is required.")
        if not self.location_id or not self.location_id.strip():
            raise ValueError("Location ID is required.")
        if not self.role_id or not self.role_id.strip():
            raise ValueError("Role is required.")
        if self.revoked_at is not None and self.granted_at > self.revoked_at:
            raise ValueError("Revocation timestamp cannot precede grant timestamp.")


def _normalize_permission_name(value: str | None) -> str:
    if value is None:
        raise ValueError("Permission name is required.")
    normalized = str(value).strip()
    if not normalized or not _PERMISSION_RE.fullmatch(normalized):
        raise ValueError(
            "Permission names must be stable identifiers using lowercase letters, digits, underscores, dots, or dashes."
        )
    return normalized


def _coerce_permissions(permissions: list[str] | list[Permission] | None) -> list[Permission]:
    if permissions is None:
        return []
    coerced: list[Permission] = []
    for permission in permissions:
        if isinstance(permission, Permission):
            coerced.append(permission)
        else:
            coerced.append(Permission(name=str(permission)))
    return coerced


def staff_has_permission(
    db: Session,
    staff_account_id: str,
    permission_name: str,
    *,
    location_id: str | None = None,
) -> bool:
    if not staff_account_id or not staff_account_id.strip():
        raise ValueError("Staff account is required.")
    normalized = _normalize_permission_name(permission_name)
    db.expire_all()
    statement = (
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == staff_account_id)
        .where(StaffLocation.revoked_at.is_(None))
    )
    if location_id is not None:
        statement = statement.where(StaffLocation.location_id == location_id)
    grants = db.scalars(statement).all()
    for grant in grants:
        if grant.role and normalized in grant.role.permission_names:
            return True
    return False


def grant_location_access(
    db: Session,
    *,
    staff_account: StaffAccount,
    location_id: str,
    role: Role,
    grantor: StaffAccount,
    granted_at: datetime | None = None,
) -> StaffLocation:
    if not staff_account or not staff_account.id:
        raise ValueError("Staff account is required.")
    if not location_id or not location_id.strip():
        raise ValueError("Location ID is required.")
    if role is None or not role.id:
        raise ValueError("Location role is required.")
    if not grantor or not grantor.id:
        raise ValueError("Grantor is required.")
    if not staff_has_permission(db, grantor.id, "staff.manage", location_id=location_id):
        raise PermissionError("Only an authorized manager can grant staff access.")

    db.expire_all()
    active_grant = db.scalar(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == staff_account.id)
        .where(StaffLocation.location_id == location_id)
        .where(StaffLocation.revoked_at.is_(None))
    )
    if active_grant is None:
        grant = StaffLocation(
            staff_account_id=staff_account.id,
            location_id=location_id,
            role_id=role.id,
            grantor_id=grantor.id,
            granted_at=granted_at,
        )
        db.add(grant)
        db.flush()
        db.expire_all()
        return grant

    active_grant.role_id = role.id
    active_grant.grantor_id = grantor.id
    active_grant.granted_at = granted_at or utcnow()
    active_grant.revoked_at = None
    active_grant.updated_at = active_grant.granted_at
    db.flush()
    db.expire_all()
    return active_grant


def revoke_location_access(
    db: Session,
    *,
    staff_account: StaffAccount,
    location_id: str,
    grantor: StaffAccount,
    revoked_at: datetime | None = None,
) -> StaffLocation | None:
    if not staff_account or not staff_account.id:
        raise ValueError("Staff account is required.")
    if not location_id or not location_id.strip():
        raise ValueError("Location ID is required.")
    if not grantor or not grantor.id:
        raise ValueError("Grantor is required.")
    if not staff_has_permission(db, grantor.id, "staff.manage", location_id=location_id):
        raise PermissionError("Only an authorized manager can revoke staff access.")

    db.expire_all()
    granted = db.scalar(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == staff_account.id)
        .where(StaffLocation.location_id == location_id)
        .where(StaffLocation.revoked_at.is_(None))
    )
    if granted is None:
        return None
    granted.revoke(at=revoked_at)
    db.flush()
    db.expire_all()
    return granted


def get_location_grant(db: Session, subject: str, location_id: str) -> LocationGrant | None:
    if not subject or not subject.strip():
        raise ValueError("Subject is required.")
    if not location_id or not location_id.strip():
        raise ValueError("Location ID is required.")
    db.expire_all()
    grant = db.scalar(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == subject)
        .where(StaffLocation.location_id == location_id)
        .where(StaffLocation.revoked_at.is_(None))
    )
    if grant is None or grant.role is None:
        return None
    db.expire(grant)
    return LocationGrant(
        role=grant.role.name,
        permissions=frozenset(grant.role.permission_names),
    )


__all__ = [
    "Permission",
    "Role",
    "StaffAccount",
    "StaffLocation",
    "grant_location_access",
    "get_location_grant",
    "revoke_location_access",
    "staff_has_permission",
]
