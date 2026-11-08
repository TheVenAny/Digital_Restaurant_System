from __future__ import annotations

from datetime import datetime, time, timedelta
from math import atan2, cos, isfinite, radians, sin, sqrt
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.domain.common import ensure_utc, get_iana_timezone, utcnow
from app.domain.locations import Location, current_service_availability
from app.domain.orders.models import Order, Payment

SCHEDULE_INTERVAL_MINUTES = 15
ACTIVE_ORDER_STATUSES = (
    "pending_payment",
    "accepted",
    "preparing",
    "ready_for_pickup",
    "out_for_delivery",
)
ACTIVE_PAYMENT_STATUSES = ("requires_action", "authorized", "paid")
EARTH_RADIUS_KM = 6371.0088
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class CheckoutValidationError(ValueError):
    """Raised when a requested checkout cannot be accepted."""


class FulfillmentValidationError(CheckoutValidationError):
    """A fulfillment failure that can include customer alternatives."""

    def __init__(self, message: str, *, alternatives: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.alternatives = alternatives or []


def _service_modes(location: Location) -> set[str]:
    configured = getattr(location, "service_modes", None)
    if configured is None:
        return {"pickup"}
    if not isinstance(configured, list) or not all(
        isinstance(mode, str) for mode in configured
    ):
        raise FulfillmentValidationError("Selected location has invalid service-mode configuration.")
    modes = set(configured)
    if not modes.issubset({"pickup", "delivery", "dine_in"}):
        raise FulfillmentValidationError("Selected location has invalid service-mode configuration.")
    return modes


def _distance_km(
    latitude: float,
    longitude: float,
    destination_latitude: float,
    destination_longitude: float,
) -> float:
    latitude_delta = radians(destination_latitude - latitude)
    longitude_delta = radians(destination_longitude - longitude)
    start_latitude = radians(latitude)
    end_latitude = radians(destination_latitude)
    haversine = (
        sin(latitude_delta / 2) ** 2
        + cos(start_latitude) * cos(end_latitude) * sin(longitude_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * atan2(sqrt(haversine), sqrt(max(0.0, 1 - haversine)))


def _delivery_is_configured_and_in_range(
    location: Location,
    *,
    delivery_address: str | None,
    delivery_latitude: float | None,
    delivery_longitude: float | None,
) -> bool:
    radius = getattr(location, "delivery_radius_km", None)
    latitude = getattr(location, "latitude", None)
    longitude = getattr(location, "longitude", None)
    if (
        not delivery_address
        or not delivery_address.strip()
        or delivery_latitude is None
        or delivery_longitude is None
        or latitude is None
        or longitude is None
        or radius is None
    ):
        return False
    try:
        radius_km = float(radius)
        location_latitude = float(latitude)
        location_longitude = float(longitude)
        destination_latitude = float(delivery_latitude)
        destination_longitude = float(delivery_longitude)
    except (TypeError, ValueError) as exc:
        raise FulfillmentValidationError("Selected location has invalid delivery-area configuration.") from exc
    if (
        not isfinite(radius_km)
        or radius_km <= 0
        or not isfinite(location_latitude)
        or not isfinite(location_longitude)
        or not isfinite(destination_latitude)
        or not isfinite(destination_longitude)
    ):
        return False
    return _distance_km(
        location_latitude,
        location_longitude,
        destination_latitude,
        destination_longitude,
    ) <= radius_km


def _location_can_fulfill(
    location: Location,
    *,
    fulfillment_method: str,
    at: datetime,
    delivery_address: str | None = None,
    delivery_latitude: float | None = None,
    delivery_longitude: float | None = None,
) -> bool:
    if not getattr(location, "active", True):
        return False
    if current_service_availability(location, at=at) != "open":
        return False
    if fulfillment_method not in _service_modes(location):
        return False
    if fulfillment_method == "delivery":
        return _delivery_is_configured_and_in_range(
            location,
            delivery_address=delivery_address,
            delivery_latitude=delivery_latitude,
            delivery_longitude=delivery_longitude,
        )
    return True


def _location_alternatives(
    db: Session | None,
    *,
    fulfillment_method: str,
    at: datetime,
    delivery_address: str | None = None,
    delivery_latitude: float | None = None,
    delivery_longitude: float | None = None,
) -> list[dict[str, Any]]:
    if db is None:
        return []
    locations = db.scalars(
        select(Location).where(Location.active.is_(True)).order_by(Location.name, Location.id)
    ).all()
    alternatives: list[dict[str, Any]] = []
    for location in locations:
        if not _location_can_fulfill(
            location,
            fulfillment_method=fulfillment_method,
            at=at,
            delivery_address=delivery_address,
            delivery_latitude=delivery_latitude,
            delivery_longitude=delivery_longitude,
        ):
            continue
        alternatives.append(
            {
                "locationId": location.id,
                "locationName": location.name,
                "fulfillmentMethod": fulfillment_method,
            }
        )
    return alternatives


def _parse_hours(location: Location) -> dict[str, list[tuple[time, time]]]:
    configured = getattr(location, "hours", None)
    if configured is None or configured == {}:
        return {}
    if not isinstance(configured, dict):
        raise FulfillmentValidationError("Selected location has invalid operating-hours configuration.")
    parsed: dict[str, list[tuple[time, time]]] = {}
    for day, intervals in configured.items():
        normalized_day = str(day).lower()
        if normalized_day not in WEEKDAYS or not isinstance(intervals, list):
            raise FulfillmentValidationError("Selected location has invalid operating-hours configuration.")
        parsed_intervals: list[tuple[time, time]] = []
        for interval in intervals:
            if not isinstance(interval, dict):
                raise FulfillmentValidationError("Selected location has invalid operating-hours configuration.")
            opening = interval.get("open")
            closing = interval.get("close")
            if not isinstance(opening, str) or not isinstance(closing, str):
                raise FulfillmentValidationError("Selected location has invalid operating-hours configuration.")
            try:
                open_time = time.fromisoformat(opening)
                close_time = time.fromisoformat(closing)
            except ValueError as exc:
                raise FulfillmentValidationError(
                    "Selected location has invalid operating-hours configuration."
                ) from exc
            if open_time.tzinfo is not None or close_time.tzinfo is not None or open_time == close_time:
                raise FulfillmentValidationError("Selected location has invalid operating-hours configuration.")
            parsed_intervals.append((open_time, close_time))
        parsed[normalized_day] = parsed_intervals
    return parsed


def _is_within_hours(value: datetime, hours: dict[str, list[tuple[time, time]]], timezone_name: str) -> bool:
    zone = get_iana_timezone(timezone_name)
    local_value = ensure_utc(value).astimezone(zone)
    local_time = local_value.timetz().replace(tzinfo=None)

    today = local_value.weekday()
    for day_offset in (0, -1):
        day_index = (today + day_offset) % 7
        intervals = hours.get(WEEKDAYS[day_index], [])
        for opening, closing in intervals:
            if (
                day_offset == 0
                and opening < closing
                and opening <= local_time < closing
            ) or (
                day_offset == 0
                and opening > closing
                and local_time >= opening
            ) or (
                day_offset == -1
                and opening > closing
                and local_time < closing
            ):
                return True
    return False


def _is_slot_aligned(value: datetime, timezone_name: str) -> bool:
    local_value = ensure_utc(value).astimezone(get_iana_timezone(timezone_name))
    return (
        local_value.minute % SCHEDULE_INTERVAL_MINUTES == 0
        and local_value.second == 0
        and local_value.microsecond == 0
    )


def _capacity_for_slot(db: Session, location_id: str, slot: datetime) -> int:
    statement = (
        select(func.count(func.distinct(Order.id)))
        .outerjoin(Payment, Payment.order_id == Order.id)
        .where(
            Order.location_id == location_id,
            Order.requested_fulfillment_at == ensure_utc(slot),
            Order.status.in_(ACTIVE_ORDER_STATUSES),
            or_(
                Order.status != "pending_payment",
                Payment.status.in_(ACTIVE_PAYMENT_STATUSES),
            ),
        )
    )
    return int(db.scalar(statement) or 0)


def _capacity_counts(
    db: Session,
    location_id: str,
    *,
    start: datetime,
    end: datetime,
) -> dict[datetime, int]:
    statement = (
        select(Order.requested_fulfillment_at, func.count(func.distinct(Order.id)))
        .outerjoin(Payment, Payment.order_id == Order.id)
        .where(
            Order.location_id == location_id,
            Order.requested_fulfillment_at >= ensure_utc(start),
            Order.requested_fulfillment_at < ensure_utc(end),
            Order.status.in_(ACTIVE_ORDER_STATUSES),
            or_(
                Order.status != "pending_payment",
                Payment.status.in_(ACTIVE_PAYMENT_STATUSES),
            ),
        )
        .group_by(Order.requested_fulfillment_at)
    )
    return {
        ensure_utc(slot): int(count)
        for slot, count in db.execute(statement)
        if slot is not None
    }


def _next_slot_after(value: datetime, timezone_name: str) -> datetime:
    zone = get_iana_timezone(timezone_name)
    local_value = ensure_utc(value).astimezone(zone)
    minutes_to_add = SCHEDULE_INTERVAL_MINUTES - (
        local_value.minute % SCHEDULE_INTERVAL_MINUTES
    )
    if minutes_to_add == SCHEDULE_INTERVAL_MINUTES:
        minutes_to_add = 0
    next_local = local_value.replace(second=0, microsecond=0) + timedelta(minutes=minutes_to_add)
    if next_local <= local_value:
        next_local += timedelta(minutes=SCHEDULE_INTERVAL_MINUTES)
    return ensure_utc(next_local)


def _schedule_alternatives(
    db: Session | None,
    location: Location,
    *,
    after: datetime,
    now: datetime,
    hours: dict[str, list[tuple[time, time]]],
) -> list[dict[str, Any]]:
    if not hours:
        return []
    timezone_name = getattr(location, "timezone", "UTC")
    candidate = _next_slot_after(max(ensure_utc(after), ensure_utc(now)), timezone_name)
    horizon_end = candidate + timedelta(hours=24)
    capacity = getattr(location, "capacity_per_slot", None)
    slot_counts: dict[datetime, int] = {}
    if capacity is not None and db is not None:
        slot_counts = _capacity_counts(
            db,
            location.id,
            start=candidate,
            end=horizon_end,
        )

    alternatives: list[dict[str, Any]] = []
    while candidate < horizon_end and len(alternatives) < 3:
        if _is_within_hours(candidate, hours, timezone_name) and (
            capacity is None
            or (db is not None and slot_counts.get(candidate, 0) < int(capacity))
        ):
            alternatives.append(
                {"requestedFulfillmentAt": ensure_utc(candidate).isoformat().replace("+00:00", "Z")}
            )
        candidate += timedelta(minutes=SCHEDULE_INTERVAL_MINUTES)
    return alternatives


def validate_fulfillment(
    *,
    db: Session | None,
    location: Location,
    fulfillment_method: str,
    requested_fulfillment_at: datetime | None = None,
    delivery_address: str | None = None,
    delivery_latitude: float | None = None,
    delivery_longitude: float | None = None,
    at: datetime | None = None,
) -> None:
    now = ensure_utc(at or utcnow())
    if getattr(location, "active", True) is False:
        raise FulfillmentValidationError("Selected location is not active.")
    if fulfillment_method not in {"pickup", "delivery", "dine_in"}:
        raise FulfillmentValidationError("Unsupported fulfillment method.")
    if current_service_availability(location, at=now) != "open":
        alternatives = _location_alternatives(
            db,
            fulfillment_method=fulfillment_method,
            at=now,
            delivery_address=delivery_address,
            delivery_latitude=delivery_latitude,
            delivery_longitude=delivery_longitude,
        )
        raise FulfillmentValidationError(
            "Selected location is not accepting orders.",
            alternatives=alternatives,
        )

    if fulfillment_method not in _service_modes(location):
        alternatives = _location_alternatives(
            db,
            fulfillment_method=fulfillment_method,
            at=now,
            delivery_address=delivery_address,
            delivery_latitude=delivery_latitude,
            delivery_longitude=delivery_longitude,
        )
        raise FulfillmentValidationError(
            f"Selected location does not offer {fulfillment_method}.",
            alternatives=alternatives,
        )

    if fulfillment_method == "delivery" and not _delivery_is_configured_and_in_range(
        location,
        delivery_address=delivery_address,
        delivery_latitude=delivery_latitude,
        delivery_longitude=delivery_longitude,
    ):
        alternatives = _location_alternatives(
            db,
            fulfillment_method="pickup",
            at=now,
        )
        raise FulfillmentValidationError(
            "Delivery is unavailable at this address; choose an available pickup location.",
            alternatives=alternatives,
        )

    if requested_fulfillment_at is None:
        return

    capacity = getattr(location, "capacity_per_slot", None)
    if capacity is not None and (
        isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0
    ):
        raise FulfillmentValidationError("Selected location has invalid scheduled-capacity configuration.")

    requested_at = ensure_utc(requested_fulfillment_at)
    timezone_name = getattr(location, "timezone", "UTC")
    try:
        get_iana_timezone(timezone_name)
    except ValueError as exc:
        raise FulfillmentValidationError(
            "Selected location has invalid time-zone configuration."
        ) from exc
    if requested_at <= now:
        raise FulfillmentValidationError(
            "Requested fulfillment time must be in the future.",
            alternatives=_schedule_alternatives(
                db, location, after=now, now=now, hours=_parse_hours(location)
            ),
        )

    if not _is_slot_aligned(requested_at, timezone_name):
        raise FulfillmentValidationError(
            f"Scheduled fulfillment times must use {SCHEDULE_INTERVAL_MINUTES}-minute increments.",
            alternatives=_schedule_alternatives(
                db, location, after=requested_at, now=now, hours=_parse_hours(location)
            ),
        )

    hours = _parse_hours(location)
    if not hours:
        raise FulfillmentValidationError(
            "Scheduled fulfillment is unavailable because location hours are not configured."
        )
    try:
        within_hours = _is_within_hours(requested_at, hours, timezone_name)
    except ValueError as exc:
        raise FulfillmentValidationError(
            "Selected location has invalid time-zone configuration."
        ) from exc
    if not within_hours:
        raise FulfillmentValidationError(
            "Requested fulfillment time is outside the location's operating hours.",
            alternatives=_schedule_alternatives(
                db, location, after=requested_at, now=now, hours=hours
            ),
        )

    if capacity is None:
        return
    if db is None:
        raise FulfillmentValidationError(
            "Scheduled capacity cannot be verified for this location."
        )

    db.scalar(
        select(Location.id)
        .where(Location.id == location.id)
        .with_for_update()
    )
    if _capacity_for_slot(db, location.id, requested_at) >= capacity:
        raise FulfillmentValidationError(
            "Requested fulfillment time is full; choose another available time.",
            alternatives=_schedule_alternatives(
                db, location, after=requested_at, now=now, hours=hours
            ),
        )


__all__ = [
    "SCHEDULE_INTERVAL_MINUTES",
    "CheckoutValidationError",
    "FulfillmentValidationError",
    "validate_fulfillment",
]
