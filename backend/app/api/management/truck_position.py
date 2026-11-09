from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.locations import CoordinatesResponse, LocationResponse
from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.common import ensure_utc, utcnow
from app.domain.locations import (
    current_service_availability,
    get_active_location,
    is_location_stale,
)
from app.domain.staff import staff_has_permission
from app.services.operational_events import publish_location_position_changed_event

router = APIRouter(prefix="/locations", tags=["Management", "Locations"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class TruckPositionUpdate(ApiModel):
    coordinates: CoordinatesResponse
    service_availability: Literal["open", "closed", "paused", "unavailable"] = Field(
        alias="serviceAvailability"
    )


@router.put(
    "/{locationId}/position",
    response_model=LocationResponse,
    summary="Record a food-truck position and current service availability",
)
def update_truck_position(
    locationId: str,
    updates: TruckPositionUpdate,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> LocationResponse:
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
    if not staff_has_permission(
        db, identity.subject, "location.manage", location_id=location.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update this location.",
        )
    if location.type != "food_truck":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Position updates are only available for food-truck locations.",
        )

    updated_at = utcnow()
    location.latitude = updates.coordinates.latitude
    location.longitude = updates.coordinates.longitude
    location.service_availability = updates.service_availability
    location.location_updated_at = updated_at
    
    # Publish event for truck position change
    publish_location_position_changed_event(db, location)
    
    db.commit()

    return LocationResponse(
        id=location.id,
        name=location.name,
        type=location.type,
        service_availability=current_service_availability(location, at=updated_at),
        coordinates=updates.coordinates,
        location_updated_at=ensure_utc(updated_at),
        location_stale=is_location_stale(location, at=updated_at),
    )


__all__ = ["router"]
