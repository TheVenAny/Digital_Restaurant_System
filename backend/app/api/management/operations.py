from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.locations import CoordinatesResponse
from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import ensure_utc, utcnow
from app.domain.locations import Location, get_active_location, is_location_stale
from app.domain.staff import StaffAccount, staff_has_permission
from app.services.operational_events import publish_location_availability_changed_event

router = APIRouter(prefix="/locations", tags=["Management", "Locations"])

_ALLOWED_SERVICE_MODES = {"dine_in", "pickup", "delivery"}
_ALLOWED_SERVICE_AVAILABILITY = {"open", "closed", "paused", "unavailable"}


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class HoursWindow(ApiModel):
    open: str = Field(alias="open")
    close: str = Field(alias="close")


class OperationsUpdate(ApiModel):
    service_availability: Literal["open", "closed", "paused", "unavailable"] | None = Field(
        default=None, alias="serviceAvailability"
    )
    service_modes: list[str] | None = Field(default=None, alias="serviceModes")
    hours: dict[str, list[dict[str, str]]] | None = None
    capacity_per_slot: int | None = Field(default=None, alias="capacityPerSlot")


class LocationOperationsResponse(ApiModel):
    id: str
    name: str
    type: Literal["restaurant", "food_truck"]
    service_availability: Literal["open", "closed", "paused", "unavailable"] = Field(
        alias="serviceAvailability"
    )
    service_modes: list[str] = Field(alias="serviceModes")
    hours: dict[str, list[dict[str, str]]] | None = None
    capacity_per_slot: int | None = Field(default=None, alias="capacityPerSlot")
    coordinates: CoordinatesResponse | None = None
    location_updated_at: datetime | None = Field(default=None, alias="locationUpdatedAt")
    location_stale: bool = Field(default=False, alias="locationStale")


def _location_operations_response(location: Location, *, at: datetime) -> LocationOperationsResponse:
    coordinates = None
    if location.latitude is not None and location.longitude is not None:
        coordinates = CoordinatesResponse(latitude=location.latitude, longitude=location.longitude)
    return LocationOperationsResponse(
        id=location.id,
        name=location.name,
        type=location.type,
        service_availability=location.service_availability,
        service_modes=location.service_modes,
        hours=location.hours,
        capacity_per_slot=location.capacity_per_slot,
        coordinates=coordinates,
        location_updated_at=(ensure_utc(location.location_updated_at) if location.location_updated_at is not None else None),
        location_stale=is_location_stale(location, at=at),
    )


def _require_manager_privilege(db: Session, *, subject: str, location_id: str) -> None:
    staff_account = db.get(StaffAccount, subject)
    if staff_account is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update this location.",
        )
    has_menu_permission = staff_has_permission(db, staff_account.id, "menu.manage", location_id=location_id)
    has_location_permission = staff_has_permission(
        db, staff_account.id, "location.manage", location_id=location_id
    )
    if not (has_menu_permission or has_location_permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update this location.",
        )


def _normalize_hours(value: dict[str, list[dict[str, str]]]) -> dict[str, list[dict[str, str]]]:
    normalized: dict[str, list[dict[str, str]]] = {}
    for weekday, windows in value.items():
        if not isinstance(weekday, str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Hours keys must be weekday names.",
            )
        if windows is None:
            normalized[weekday] = []
            continue
        if not isinstance(windows, list):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Hours for '{weekday}' must be an array of open/close windows.",
            )
        cleaned: list[dict[str, str]] = []
        for window in windows:
            if not isinstance(window, dict):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Hours for '{weekday}' contain invalid window data.",
                )
            start = str(window.get("open", "")).strip()
            end = str(window.get("close", "")).strip()
            if not start or not end:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Hours for '{weekday}' require both open and close values.",
                )
            cleaned.append({"open": start, "close": end})
        normalized[weekday] = cleaned
    return normalized


@router.patch(
    "/{locationId}/operations",
    response_model=LocationOperationsResponse,
    summary="Update location operating hours, service modes, and availability",
)
def update_location_operations(
    locationId: str,
    updates: OperationsUpdate,
    identity: AuthIdentity = Depends(get_current_identity),
    db: Session = Depends(get_db),
) -> LocationOperationsResponse:
    if not locationId or not locationId.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A location identifier is required.",
        )
    location = get_active_location(db, locationId)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found.",
        )
    _require_manager_privilege(db, subject=identity.subject, location_id=location.id)

    if updates.service_availability is not None:
        normalized_value = updates.service_availability.strip().lower()
        if normalized_value not in _ALLOWED_SERVICE_AVAILABILITY:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Service availability must be one of: open, closed, paused, unavailable.",
            )
        location.service_availability = normalized_value

    if updates.service_modes is not None:
        cleaned_modes: list[str] = []
        seen: set[str] = set()
        for mode in updates.service_modes:
            normalized_mode = str(mode).strip().lower()
            if normalized_mode not in _ALLOWED_SERVICE_MODES:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Service modes must be one of: dine_in, pickup, delivery.",
                )
            if normalized_mode not in seen:
                cleaned_modes.append(normalized_mode)
                seen.add(normalized_mode)
        location.service_modes = cleaned_modes

    if updates.hours is not None:
        location.hours = _normalize_hours(updates.hours)

    if updates.capacity_per_slot is not None:
        if updates.capacity_per_slot <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Capacity per slot must be greater than zero.",
            )
        location.capacity_per_slot = updates.capacity_per_slot

    # Publish event for location availability changes
    publish_location_availability_changed_event(db, location)
    
    db.commit()
    return _location_operations_response(location, at=utcnow())


__all__ = ["router"]
