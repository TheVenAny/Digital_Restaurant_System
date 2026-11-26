from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import AuthIdentity, get_current_identity
from app.db.session import get_db
from app.domain.locations import get_active_location
from app.domain.menu import (
    MenuItem,
    MenuItemLocation,
    get_location_menu,
    menu_option_choices,
    menu_option_limits,
    menu_option_price_delta,
)
from app.domain.staff import StaffAccount, staff_has_permission

router = APIRouter(prefix="/locations", tags=["Management", "Menu"])


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class MoneyInput(ApiModel):
    amount_minor: int = Field(alias="amountMinor", ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class MenuItemInput(ApiModel):
    id: str
    name: str
    price: MoneyInput | None = None
    available: bool = True
    options: list[dict[str, Any]] = Field(default_factory=list)
    dietary_attributes: list[str] = Field(default_factory=list, alias="dietaryAttributes")
    nutrition: dict[str, Any] | None = None
    allergen_information: str | None = Field(default=None, alias="allergenInformation")
    description: str | None = None


class MoneyResponse(ApiModel):
    amount_minor: int = Field(alias="amountMinor", ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class MenuItemResponse(ApiModel):
    id: str
    name: str
    price: MoneyResponse
    available: bool
    options: list[dict[str, Any]] = Field(default_factory=list)
    dietary_attributes: list[str] = Field(alias="dietaryAttributes")
    nutrition: dict[str, Any] | None = None
    allergen_information: str | None = Field(default=None, alias="allergenInformation")
    description: str | None = None


def _client_menu_options(options: list[dict[str, Any]], currency: str) -> list[dict[str, Any]]:
    transformed: list[dict[str, Any]] = []
    for option in options:
        minimum, maximum = menu_option_limits(option)
        choices: list[dict[str, Any]] = []
        for selection in menu_option_choices(option):
            choice: dict[str, Any] = {
                "id": selection.get("id"),
                "name": selection.get("name", selection.get("id")),
            }
            price_delta = menu_option_price_delta(selection)
            if price_delta:
                choice["priceAdjustment"] = {
                    "amountMinor": price_delta,
                    "currency": currency,
                }
            choices.append(choice)
        transformed.append(
            {
                "id": option.get("id"),
                "name": option.get("name"),
                "required": option.get("required", False),
                "minSelections": minimum,
                "maxSelections": maximum,
                "choices": choices,
            }
        )
    return transformed


def _require_manager_privilege(db: Session, *, subject: str, location_id: str) -> None:
    staff_account = db.get(StaffAccount, subject)
    if staff_account is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update this location menu.",
        )
    has_menu_permission = staff_has_permission(
        db, staff_account.id, "menu.manage", location_id=location_id
    )
    has_location_permission = staff_has_permission(
        db, staff_account.id, "location.manage", location_id=location_id
    )
    if not (has_menu_permission or has_location_permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an authorized manager can update this location menu.",
        )


def _menu_item_response(
    location_id: str, db: Session, item: MenuItem, item_location: MenuItemLocation
) -> MenuItemResponse:
    price_minor = (
        item_location.price_minor if item_location.price_minor is not None else item.price_minor
    )
    currency = item_location.currency or item.currency
    return MenuItemResponse(
        id=item.id,
        name=item.name,
        price=MoneyResponse(amountMinor=price_minor, currency=currency),
        available=bool(item_location.available),
        options=_client_menu_options(item.options, currency),
        dietary_attributes=item.dietary_attributes,
        nutrition=item.nutrition,
        allergen_information=item.allergen_information,
        description=item.description,
    )


def _location_menu_snapshot(db: Session, location_id: str) -> list[MenuItemResponse]:
    rows = get_location_menu(db, location_id)
    payload: list[MenuItemResponse] = []
    for item, item_location in rows:
        payload.append(_menu_item_response(location_id, db, item, item_location))
    return payload


@router.get(
    "/{locationId}/menu",
    response_model=list[MenuItemResponse],
    summary="Get a location's configured menu items, prices, and availability",
)
def get_managed_location_menu(
    locationId: str,
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> list[MenuItemResponse]:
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
    return _location_menu_snapshot(db, location.id)


@router.put(
    "/{locationId}/menu",
    response_model=list[MenuItemResponse],
    summary="Update a location's menu items and prices",
)
def update_location_menu(
    locationId: str,
    items: list[MenuItemInput],
    identity: Annotated[AuthIdentity, Depends(get_current_identity)],
    db: Annotated[Session, Depends(get_db)],
) -> list[MenuItemResponse]:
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

    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one menu item is required.",
        )

    for item in items:
        item_id = item.id.strip()
        if not item_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Each menu item requires an identifier.",
            )
        item_name = item.name.strip()
        if not item_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Menu item '{item_id}' must have a name.",
            )

        menu_item = db.get(MenuItem, item_id)
        if menu_item is None:
            menu_item = MenuItem(
                id=item_id,
                name=item_name,
                price_minor=item.price.amount_minor if item.price is not None else 0,
                currency=item.price.currency if item.price is not None else "USD",
                options=item.options,
                dietary_attributes=item.dietary_attributes,
                nutrition=item.nutrition,
                allergen_information=item.allergen_information,
                description=item.description,
            )
            db.add(menu_item)
        else:
            menu_item.name = item_name
            menu_item.description = item.description
            menu_item.options = item.options
            menu_item.dietary_attributes = item.dietary_attributes
            menu_item.nutrition = item.nutrition
            menu_item.allergen_information = item.allergen_information
            menu_item.active = True
            if item.price is not None:
                menu_item.price_minor = item.price.amount_minor
                menu_item.currency = item.price.currency
        db.flush()

        existing_link = db.scalar(
            select(MenuItemLocation).where(
                MenuItemLocation.location_id == location.id,
                MenuItemLocation.menu_item_id == item_id,
            )
        )

        previous_available = None
        if existing_link is None:
            existing_link = MenuItemLocation(
                location_id=location.id,
                menu_item_id=item_id,
                available=item.available,
            )
            db.add(existing_link)
        else:
            previous_available = existing_link.available

        existing_link.available = bool(item.available)
        if item.price is not None:
            existing_link.price_minor = item.price.amount_minor
            existing_link.currency = item.price.currency
        db.flush()

        # Publish menu availability changed event if availability toggled
        if previous_available is not None and previous_available != existing_link.available:
            from app.services.inventory_events import publish_menu_availability_changed_event

            publish_menu_availability_changed_event(
                db,
                item_id,
                location.id,
                existing_link.available,
                reason="manual_update",
            )

    db.commit()
    return _location_menu_snapshot(db, location.id)


__all__ = ["router"]
