from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, Integer, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.base import Base
from app.domain.common import ensure_utc, utcnow

LocationType = Literal["restaurant", "food_truck"]
ServiceAvailability = Literal["open", "closed", "paused", "unavailable"]
TRUCK_LOCATION_STALE_AFTER = timedelta(minutes=15)


class Location(Base):
    __tablename__ = "locations"
    __table_args__ = (
        CheckConstraint(
            "type IN ('restaurant', 'food_truck')",
            name="ck_locations_type",
        ),
        CheckConstraint(
            "service_availability IN ('open', 'closed', 'paused', 'unavailable')",
            name="ck_locations_service_availability",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_locations_coordinates_pair",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_locations_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_locations_longitude_range",
        ),
        CheckConstraint(
            "delivery_radius_km IS NULL OR delivery_radius_km > 0",
            name="ck_locations_delivery_radius_positive",
        ),
        CheckConstraint(
            "capacity_per_slot IS NULL OR capacity_per_slot > 0",
            name="ck_locations_capacity_per_slot_positive",
        ),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    address: Mapped[str | None] = mapped_column(String(500))
    service_availability: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unavailable"
    )
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    location_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    service_modes: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=lambda: ["pickup"]
    )
    hours: Mapped[dict[str, list[dict[str, str]]] | None] = mapped_column(JSON)
    delivery_radius_km: Mapped[float | None] = mapped_column(Float)
    capacity_per_slot: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)


def is_location_stale(location: Location, *, at: datetime | None = None) -> bool:
    if location.type != "food_truck":
        return False
    if location.location_updated_at is None:
        return True
    current_time = ensure_utc(at) if at is not None else utcnow()
    updated_at = ensure_utc(location.location_updated_at)
    return current_time - updated_at > TRUCK_LOCATION_STALE_AFTER


def current_service_availability(
    location: Location, *, at: datetime | None = None
) -> ServiceAvailability:
    if (
        location.type == "food_truck"
        and location.service_availability == "open"
        and is_location_stale(location, at=at)
    ):
        return "unavailable"
    if location.service_availability in {"open", "closed", "paused", "unavailable"}:
        return location.service_availability
    return "unavailable"


def get_active_location(db: Session, location_id: str) -> Location | None:
    return db.scalar(
        select(Location).where(Location.id == location_id, Location.active.is_(True))
    )


__all__ = [
    "TRUCK_LOCATION_STALE_AFTER",
    "Location",
    "LocationType",
    "ServiceAvailability",
    "current_service_availability",
    "get_active_location",
    "is_location_stale",
]
