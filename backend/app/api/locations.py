from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.domain.common import Money, ensure_utc, utcnow
from app.domain.locations import (
    Location,
    current_service_availability,
    get_active_location,
    is_location_stale,
)
from app.domain.menu import get_location_menu, menu_option_choices, menu_option_limits, menu_option_price_delta

router = APIRouter(tags=["Locations", "Menu"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class CoordinatesResponse(ApiModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class LocationResponse(ApiModel):
    id: str
    name: str
    type: Literal["restaurant", "food_truck"]
    service_availability: Literal["open", "closed", "paused", "unavailable"] = Field(
        alias="serviceAvailability"
    )
    coordinates: CoordinatesResponse | None
    location_updated_at: datetime | None = Field(alias="locationUpdatedAt")
    location_stale: bool = Field(alias="locationStale")


class MoneyResponse(ApiModel):
    amount_minor: int = Field(alias="amountMinor", ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


def _transform_options_for_client(options: list[dict[str, Any]], currency: str) -> list[dict[str, Any]]:
    """Expose menu choice limits and minor-unit prices to the customer app."""
    transformed = []
    for option in options:
        minimum, maximum = menu_option_limits(option)
        transformed_option = {
            'id': option.get('id'),
            'name': option.get('name'),
            'required': option.get('required', False),
            'minSelections': minimum,
            'maxSelections': maximum,
            'choices': []
        }

        for selection in menu_option_choices(option):
            choice = {
                'id': selection.get('id'),
                'name': selection.get('name', selection['id']),
            }
            # Only include priceAdjustment if there's a delta
            price_delta = menu_option_price_delta(selection)
            if price_delta != 0:
                choice['priceAdjustment'] = {
                    'amountMinor': price_delta,
                    'currency': currency,
                }
            transformed_option['choices'].append(choice)

        transformed.append(transformed_option)

    return transformed


class MenuItemResponse(ApiModel):
    id: str
    name: str
    price: MoneyResponse
    available: bool
    options: list[dict[str, Any]]
    dietary_attributes: list[str] = Field(alias="dietaryAttributes")
    nutrition: dict[str, Any] | None
    allergen_information: str | None = Field(alias="allergenInformation")
    description: str | None


def _location_response(location: Location, *, at: datetime) -> LocationResponse:
    coordinates = None
    if location.latitude is not None and location.longitude is not None:
        coordinates = CoordinatesResponse(
            latitude=location.latitude,
            longitude=location.longitude,
        )
    location_updated_at = (
        ensure_utc(location.location_updated_at)
        if location.location_updated_at is not None
        else None
    )
    return LocationResponse(
        id=location.id,
        name=location.name,
        type=location.type,
        service_availability=current_service_availability(location, at=at),
        coordinates=coordinates,
        location_updated_at=location_updated_at,
        location_stale=is_location_stale(location, at=at),
    )


@router.get(
    "/locations",
    response_model=list[LocationResponse],
    summary="List locations and current service availability",
)
def list_locations(db: Annotated[Session, Depends(get_db)]) -> list[LocationResponse]:
    at = utcnow()
    locations = db.scalars(
        select(Location)
        .where(Location.active.is_(True))
        .order_by(Location.name, Location.id)
    )
    return [_location_response(location, at=at) for location in locations]


@router.get(
    "/locations/{locationId}/menu",
    response_model=list[MenuItemResponse],
    summary="Get a location-specific menu and current availability",
)
def get_menu(
    locationId: str,
    db: Annotated[Session, Depends(get_db)],
) -> list[MenuItemResponse]:
    location = get_active_location(db, locationId)
    if location is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found.",
        )

    at = utcnow()
    location_is_open = current_service_availability(location, at=at) == "open"
    menu: list[MenuItemResponse] = []
    for item, item_location in get_location_menu(db, locationId):
        price_minor = (
            item_location.price_minor
            if item_location.price_minor is not None
            else item.price_minor
        )
        currency = item_location.currency or item.currency
        price = Money(price_minor, currency)
        transformed_options = _transform_options_for_client(item.options, currency)

        menu.append(
            MenuItemResponse(
                id=item.id,
                name=item.name,
                price=MoneyResponse(amountMinor=price.amount, currency=price.currency),
                available=item_location.available and location_is_open,
                options=transformed_options,
                dietary_attributes=item.dietary_attributes,
                nutrition=item.nutrition,
                allergen_information=item.allergen_information,
                description=item.description,
            )
        )
    return menu


__all__ = ["router"]
