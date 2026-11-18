from __future__ import annotations

from datetime import timedelta

import pytest

from app.domain.common import utcnow
from app.domain.locations import Location
from app.domain.menu import MenuItem
from app.services.orders import CheckoutValidationError, calculate_order_totals, validate_checkout


def test_calculate_order_totals_applies_discount_and_fees() -> None:
    totals = calculate_order_totals(
        [
            {"menu_item_id": "burger", "quantity": 2, "unit_price_minor": 1000},
            {"menu_item_id": "drink", "quantity": 1, "unit_price_minor": 400},
        ],
        discount_minor=150,
        tax_minor=120,
        fees_minor=50,
        tip_minor=100,
    )

    assert totals.subtotal_minor == 2400
    assert totals.discount_minor == 150
    assert totals.total_minor == 2520
    assert totals.currency == "USD"


def test_validate_checkout_rejects_unavailable_or_mismatched_data() -> None:
    location = Location(
        id="truck", 
        name="Lunch Truck",
        type="food_truck",
        service_availability="open",
        location_updated_at=utcnow() - timedelta(minutes=5),
        latitude=41.5,
        longitude=-87.2,
    )
    menu_item = MenuItem(
        id="burger",
        name="Burger",
        price_minor=1000,
        currency="USD",
        options=[{"id": "cheese", "required": True, "min": 1, "max": 1, "choices": ["american", "pepperjack"]}],
    )
    valid_items = [{
        "menu_item_id": "burger",
        "quantity": 2,
        "unit_price_minor": 1000,
        "selected_options": [{"id": "cheese", "value": "american"}],
    }]

    totals = validate_checkout(
        items=valid_items,
        location=location,
        menu_items={"burger": menu_item},
    )
    assert totals.subtotal_minor == 2000
    assert totals.total_minor == 2000

    with pytest.raises(CheckoutValidationError, match="changed"):
        validate_checkout(
            items=[{**valid_items[0], "unit_price_minor": 950}],
            location=location,
            menu_items={"burger": menu_item},
        )

    closed_location = Location(
        id="closed-truck",
        name="Closed Truck",
        type="food_truck",
        service_availability="closed",
        location_updated_at=utcnow() - timedelta(minutes=5),
    )
    with pytest.raises(CheckoutValidationError, match="not accepting"):
        validate_checkout(
            items=valid_items,
            location=closed_location,
            menu_items={"burger": menu_item},
        )


@pytest.mark.parametrize(
    ("option_ids", "error"),
    [
        ([], "Choose between 1 and 1"),
        (["single", "ranch"], "is not valid"),
        (["single", "bacon", "bacon"], "selected more than once"),
        (["single", "double"], "Choose between 1 and 1"),
    ],
)
def test_checkout_rejects_invalid_ingredient_choices(option_ids, error) -> None:
    location = Location(
        id="restaurant",
        name="Restaurant",
        type="restaurant",
        service_availability="open",
    )
    burger = MenuItem(
        id="burger",
        name="Burger",
        price_minor=1000,
        options=[
            {"id": "size", "required": True, "choices": ["single", "double"]},
            {"id": "toppings", "choices": ["bacon"]},
        ],
    )
    with pytest.raises(CheckoutValidationError, match=error):
        validate_checkout(
            items=[{"menuItemId": burger.id, "unitPriceMinor": 1000, "optionIds": option_ids}],
            location=location,
            menu_items={burger.id: burger},
        )
