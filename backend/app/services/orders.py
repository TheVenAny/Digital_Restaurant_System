from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, is_dataclass, replace
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.domain.menu import (
    MenuItem,
    MenuItemLocation,
    menu_option_choices,
    menu_option_limits,
    menu_option_price_delta,
)
from app.domain.orders.models import OrderItem
from app.services.fulfillment import CheckoutValidationError, validate_fulfillment


@dataclass(frozen=True, slots=True)
class OrderTotals:
    subtotal_minor: int
    discount_minor: int = 0
    tax_minor: int = 0
    fees_minor: int = 0
    tip_minor: int = 0
    total_minor: int = 0
    currency: str = "USD"
    line_items: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)
    estimate_minutes: int | None = None


@dataclass(frozen=True, slots=True)
class CheckoutLineItem:
    menu_item_id: str
    quantity: int
    unit_price_minor: int
    currency: str
    selected_options: tuple[dict[str, Any], ...] = ()
    notes: str | None = None
    name: str | None = None

    @property
    def line_total_minor(self) -> int:
        return self.unit_price_minor * self.quantity


def _as_int(value: Any, *, field_name: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise CheckoutValidationError(f"{field_name} must be an integer minor-unit value.") from exc
    if number < 0:
        raise CheckoutValidationError(f"{field_name} cannot be negative.")
    return number


def _as_mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "__dict__"):
        return vars(value)
    raise CheckoutValidationError("Each order item must be a mapping or object with its fields.")


def _normalize_item(item: Any) -> CheckoutLineItem:
    payload = _as_mapping(item)
    menu_item_id = str(payload.get("menu_item_id") or payload.get("menuItemId") or "").strip()
    if not menu_item_id:
        raise CheckoutValidationError("Every checkout item must include a menu item id.")
    quantity = _as_int(payload.get("quantity", 1), field_name="quantity")
    if quantity <= 0:
        raise CheckoutValidationError("Checkout items must have a quantity greater than zero.")
    unit_price_minor = _as_int(
        payload.get("unit_price_minor")
        if payload.get("unit_price_minor") is not None
        else payload.get("unitPriceMinor")
        if payload.get("unitPriceMinor") is not None
        else payload.get("price_minor")
        if payload.get("price_minor") is not None
        else payload.get("priceminor")
        if payload.get("priceminor") is not None
        else payload.get("amount_minor")
        if payload.get("amount_minor") is not None
        else payload.get("amountMinor")
        if payload.get("amountMinor") is not None
        else 0,
        field_name="unit_price_minor",
    )
    currency = str(payload.get("currency") or "USD").upper()
    selected_options = payload.get("selected_options")
    if selected_options is None:
        selected_options = payload.get("options")
    if selected_options is None:
        selected_options = payload.get("selectedOptions")
    if selected_options is None:
        selected_options = payload.get("optionIds")
    if selected_options is None:
        selected_options = []
    if not isinstance(selected_options, Sequence) or isinstance(selected_options, (str, bytes)):
        raise CheckoutValidationError("Selected options must be a list of option selections.")
    selected = [dict(choice) if isinstance(choice, Mapping) else {"id": choice} for choice in selected_options]
    notes = payload.get("notes")
    name = payload.get("name") or payload.get("item_name") or payload.get("itemName")
    return CheckoutLineItem(
        menu_item_id=menu_item_id,
        quantity=quantity,
        unit_price_minor=unit_price_minor,
        currency=currency,
        selected_options=tuple(selected),
        notes=str(notes) if notes is not None else None,
        name=str(name) if name is not None else None,
    )


def calculate_order_totals(
    items: Sequence[Any],
    *,
    discount_minor: int = 0,
    tax_minor: int = 0,
    fees_minor: int = 0,
    tip_minor: int = 0,
    currency: str | None = None,
) -> OrderTotals:
    if items is None:
        raise CheckoutValidationError("Checkout requires at least one item.")
    if isinstance(items, (Mapping, CheckoutLineItem)):
        items = [items]
    normalized = [_normalize_item(item) for item in items]
    if not normalized:
        raise CheckoutValidationError("Checkout requires at least one item.")
    base_currency = currency or normalized[0].currency
    subtotal_minor = sum(item.line_total_minor for item in normalized)
    discount_minor_value = _as_int(discount_minor, field_name="discount_minor")
    tax_minor_value = _as_int(tax_minor, field_name="tax_minor")
    fees_minor_value = _as_int(fees_minor, field_name="fees_minor")
    tip_minor_value = _as_int(tip_minor, field_name="tip_minor")
    total_minor = subtotal_minor + tax_minor_value + fees_minor_value + tip_minor_value - discount_minor_value
    if total_minor < 0:
        total_minor = 0
    return OrderTotals(
        subtotal_minor=subtotal_minor,
        discount_minor=discount_minor_value,
        tax_minor=tax_minor_value,
        fees_minor=fees_minor_value,
        tip_minor=tip_minor_value,
        total_minor=total_minor,
        currency=base_currency,
        line_items=tuple(_as_mapping(item) for item in normalized),
    )


def _resolve_menu_item(
    db: Session | None,
    *,
    menu_item_id: str,
    location_id: str | None,
) -> tuple[MenuItem | None, MenuItemLocation | None]:
    if db is None:
        return None, None
    item = db.get(MenuItem, menu_item_id)
    if item is None:
        return None, None
    if location_id is None:
        return item, None
    from sqlalchemy import select

    location_item = db.scalar(
        select(MenuItemLocation).where(
            MenuItemLocation.location_id == location_id,
            MenuItemLocation.menu_item_id == menu_item_id,
        )
    )
    return item, location_item


def _apply_menu_options(menu_item: Any, line_item: CheckoutLineItem) -> CheckoutLineItem:
    groups = getattr(menu_item, "options", None) or []
    choices_by_id: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for group in groups:
        for choice in menu_option_choices(group):
            choices_by_id.setdefault(choice["id"], []).append((group["id"], choice))

    counts: dict[str, int] = {}
    seen: set[tuple[str, str]] = set()
    selections = []
    price = line_item.unit_price_minor
    for selection in line_item.selected_options:
        choice_id = str(
            selection.get("choice_id") or selection.get("value") or
            selection.get("id") or selection.get("option_id") or selection.get("optionId") or ""
        )
        matches = choices_by_id.get(choice_id, [])
        if selection.get("value"):
            group_id = selection.get("option_id") or selection.get("id")
            if group_id:
                matches = [match for match in matches if match[0] == group_id]
        if len(matches) != 1:
            raise CheckoutValidationError(f"Choice '{choice_id}' is not valid for '{menu_item.name}'.")
        group_id, choice = matches[0]
        if (group_id, choice_id) in seen:
            raise CheckoutValidationError(f"Choice '{choice_id}' was selected more than once for '{menu_item.name}'.")
        seen.add((group_id, choice_id))
        counts[group_id] = counts.get(group_id, 0) + 1
        price += menu_option_price_delta(choice)
        selections.append({"option_id": choice_id, "name": choice.get("name", choice_id)})

    for group in groups:
        minimum, maximum = menu_option_limits(group)
        count = counts.get(group["id"], 0)
        if not minimum <= count <= maximum:
            raise CheckoutValidationError(
                f"Choose between {minimum} and {maximum} options for "
                f"'{group.get('name', group['id'])}' on '{menu_item.name}'."
            )
    return replace(line_item, unit_price_minor=price, selected_options=tuple(selections))


def build_checkout_order_items(totals: OrderTotals) -> list[OrderItem]:
    return [
        OrderItem(
            menu_item_id=line["menu_item_id"],
            item_name=line["name"],
            item_price_minor=line["unit_price_minor"],
            quantity=line["quantity"],
            selected_options=line["selected_options"],
            notes=line["notes"],
            line_total_minor=line["unit_price_minor"] * line["quantity"],
            currency=totals.currency,
        )
        for line in totals.line_items
    ]


def validate_checkout(
    *,
    items: Sequence[Any] | None,
    location: Any | None = None,
    fulfillment_method: str = "pickup",
    requested_fulfillment_at: datetime | None = None,
    delivery_address: str | None = None,
    delivery_latitude: float | None = None,
    delivery_longitude: float | None = None,
    db: Session | None = None,
    location_id: str | None = None,
    menu_items: Mapping[str, Any] | None = None,
    discount_minor: int = 0,
    tax_minor: int = 0,
    fees_minor: int = 0,
    tip_minor: int = 0,
    currency: str | None = None,
) -> OrderTotals:
    if items is None:
        raise CheckoutValidationError("Checkout requires at least one item.")
    if isinstance(items, (Mapping, CheckoutLineItem)):
        items = [items]

    normalized_items = [_normalize_item(item) for item in items]
    if not normalized_items:
        raise CheckoutValidationError("Checkout requires at least one item.")

    if location is None and location_id is not None and db is not None:
        from app.domain.locations import get_active_location

        location = get_active_location(db, location_id)

    if location is None and location_id is not None:
        raise CheckoutValidationError("Selected location not found.")

    validate_fulfillment(
        db=db,
        location=location,
        fulfillment_method=fulfillment_method,
        requested_fulfillment_at=requested_fulfillment_at,
        delivery_address=delivery_address,
        delivery_latitude=delivery_latitude,
        delivery_longitude=delivery_longitude,
    )

    resolved_menu_items: dict[str, Any] = dict(menu_items or {})
    if db is not None and location_id is not None:
        from sqlalchemy import select

        rows = db.execute(
            select(MenuItem, MenuItemLocation)
            .join(MenuItemLocation, MenuItemLocation.menu_item_id == MenuItem.id)
            .where(MenuItemLocation.location_id == location_id)
        ).all()
        resolved_menu_items.update({menu_item.id: menu_item for menu_item, _ in rows})

    priced_items = []
    for line_item in normalized_items:
        menu_item = resolved_menu_items.get(line_item.menu_item_id)
        if menu_item is None and db is not None:
            menu_item = db.get(MenuItem, line_item.menu_item_id)
        if menu_item is None:
            raise CheckoutValidationError(f"Menu item '{line_item.menu_item_id}' was not found.")
        if getattr(menu_item, "active", True) is False:
            raise CheckoutValidationError(f"Menu item '{line_item.menu_item_id}' is no longer available.")

        location_override: MenuItemLocation | None = None
        if db is not None and location_id is not None:
            from sqlalchemy import select

            location_override = db.scalar(
                select(MenuItemLocation).where(
                    MenuItemLocation.location_id == location_id,
                    MenuItemLocation.menu_item_id == line_item.menu_item_id,
                )
            )
        if location_override is not None and getattr(location_override, "available", True) is False:
            raise CheckoutValidationError(f"Menu item '{line_item.menu_item_id}' is unavailable at the selected location.")
        if db is not None and location_id is not None and location_override is None:
            raise CheckoutValidationError(
                f"Menu item '{line_item.menu_item_id}' is unavailable at the selected location."
            )

        if location_override is not None and location_override.price_minor is not None:
            expected_price = int(location_override.price_minor)
            if line_item.unit_price_minor != expected_price:
                raise CheckoutValidationError(
                    f"The price for '{line_item.menu_item_id}' changed from {line_item.unit_price_minor} to {expected_price}."
                )
        elif getattr(menu_item, "price_minor", None) is not None:
            expected_price = int(menu_item.price_minor)
            if line_item.unit_price_minor != expected_price:
                raise CheckoutValidationError(
                    f"The price for '{line_item.menu_item_id}' changed from {line_item.unit_price_minor} to {expected_price}."
                )

        priced_items.append(_apply_menu_options(
            menu_item,
            replace(
                line_item,
                name=menu_item.name,
                currency=(location_override.currency if location_override else None) or menu_item.currency,
            ),
        ))
        
        # TODO: Enable inventory checking when ingredient stock system is complete
        # if db is not None and location_id is not None:
        #     from app.domain.menu import check_menu_item_available_at_location
        #     if not check_menu_item_available_at_location(db, line_item.menu_item_id, location_id):
        #         raise CheckoutValidationError(
        #             f"Menu item '{line_item.menu_item_id}' is unavailable due to insufficient ingredient stock at the selected location."
        #         )


    return calculate_order_totals(
        priced_items,
        discount_minor=discount_minor,
        tax_minor=tax_minor,
        fees_minor=fees_minor,
        tip_minor=tip_minor,
        currency=currency,
    )


__all__ = [
    "CheckoutLineItem",
    "CheckoutValidationError",
    "OrderTotals",
    "calculate_order_totals",
    "validate_checkout",
]
