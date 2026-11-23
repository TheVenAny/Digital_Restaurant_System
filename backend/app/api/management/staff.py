from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.staff import (
    Role,
    StaffAccount,
    StaffLocation,
    grant_location_access,
    revoke_location_access,
    staff_has_permission,
)

router = APIRouter(prefix="/staff", tags=["Management", "Staff"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class StaffLocationAssignment(ApiModel):
    location_id: str = Field(alias="locationId")
    role: str
    revoked: bool = False

    @property
    def location_id_value(self) -> str:
        return self.location_id.strip()

    @property
    def is_explicit_action(self) -> bool:
        return "revoked" in self.model_fields_set


class StaffLocationAssignmentResponse(ApiModel):
    location_id: str = Field(alias="locationId")
    role: str
    granted_at: datetime | None = Field(default=None, alias="grantedAt")
    revoked_at: datetime | None = Field(default=None, alias="revokedAt")


def _coerce_role(db: Session, role_name: str) -> Role:
    normalized = role_name.strip()
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Role name is required.",
        )
    role = db.scalar(select(Role).where(Role.name == normalized))
    if role is None:
        role = Role(name=normalized)
        db.add(role)
        db.flush()
    return role


async def _refresh_relevant_subscriptions(
    request: Request,
    *,
    staff_id: str,
    revoked_locations: set[str],
    affected_locations: set[str],
) -> None:
    manager = getattr(request.app.state, "events_manager", None)
    if manager is None:
        return
    for subscription in list(manager._subscriptions.values()):
        if subscription.identity.subject != staff_id:
            continue
        if subscription.location_id is None:
            continue
        if (
            subscription.location_id in affected_locations
            or subscription.location_id in revoked_locations
        ):
            await manager.reauthorize(subscription.subscription_id)


@router.put(
    "/{staffId}/locations",
    response_model=list[StaffLocationAssignmentResponse],
    summary="Grant or revoke staff role and location assignments",
)
async def update_staff_locations(
    staffId: str,
    assignments: list[StaffLocationAssignment],
    request: Request,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> list[StaffLocationAssignmentResponse]:
    if not staffId or not staffId.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A staff identifier is required.",
        )

    target_staff = db.get(StaffAccount, staffId)
    if target_staff is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff member not found.",
        )

    grantor = db.get(StaffAccount, identity.subject)
    if grantor is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update staff locations.",
        )

    seen_locations: set[str] = set()
    requested_locations: dict[str, str] = {}
    requested_revocations: set[str] = set()
    explicit_actions = any(assignment.is_explicit_action for assignment in assignments)
    for assignment in assignments:
        location_id = assignment.location_id_value
        role_name = assignment.role.strip()
        if not location_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Location ID is required.",
            )
        if not role_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Role name is required.",
            )
        if location_id in seen_locations:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Each location may only be assigned once.",
            )
        if not staff_has_permission(db, grantor.id, "staff.manage", location_id=location_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an authorized manager can update staff locations for this location.",
            )
        seen_locations.add(location_id)
        if assignment.revoked:
            requested_revocations.add(location_id)
        else:
            requested_locations[location_id] = role_name

    active_grants = db.scalars(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == target_staff.id)
        .where(StaffLocation.revoked_at.is_(None))
    ).all()
    revoked_locations = set()
    for active in active_grants:
        should_revoke = active.location_id in requested_revocations or (
            not explicit_actions and active.location_id not in requested_locations
        )
        if should_revoke:
            revoke_location_access(
                db,
                staff_account=target_staff,
                location_id=active.location_id,
                grantor=grantor,
            )
            revoked_locations.add(active.location_id)

    affected_locations = set(requested_locations) | requested_revocations
    for location_id, role_name in requested_locations.items():
        role = _coerce_role(db, role_name)
        grant_location_access(
            db,
            staff_account=target_staff,
            location_id=location_id,
            role=role,
            grantor=grantor,
        )

    db.commit()
    await _refresh_relevant_subscriptions(
        request,
        staff_id=target_staff.id,
        revoked_locations=revoked_locations,
        affected_locations=affected_locations,
    )

    refreshed_grants = db.scalars(
        select(StaffLocation)
        .where(StaffLocation.staff_account_id == target_staff.id)
        .order_by(StaffLocation.location_id)
    ).all()
    payload = []
    for grant in refreshed_grants:
        payload.append(
            StaffLocationAssignmentResponse(
                location_id=grant.location_id,
                role=grant.role.name if grant.role is not None else "",
                granted_at=grant.granted_at,
                revoked_at=grant.revoked_at,
            )
        )
    return payload


__all__ = ["router"]
