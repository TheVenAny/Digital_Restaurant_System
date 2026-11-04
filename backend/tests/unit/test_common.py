from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.common import (
    Money,
    MoneyError,
    ensure_utc,
    generate_opaque_id,
    get_iana_timezone,
    localize_for_timezone,
    utc_isoformat,
    utcnow,
)


def test_utc_helpers_normalize_to_utc() -> None:
    naive = datetime(2025, 1, 1, 12, 0, 0)
    assert ensure_utc(naive) == naive.replace(tzinfo=timezone.utc)

    utc_value = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    offset_value = datetime(2025, 1, 1, 7, 0, 0, tzinfo=timezone(timedelta(hours=-5)))
    assert ensure_utc(offset_value) == utc_value
    assert utc_isoformat(utc_value) == "2025-01-01T12:00:00Z"
    assert utcnow().tzinfo == timezone.utc


def test_iana_timezone_validation() -> None:
    zone = get_iana_timezone("America/Chicago")
    assert zone.key == "America/Chicago"
    assert get_iana_timezone("UTC").key == "UTC"
    assert get_iana_timezone("Etc/UTC").key == "Etc/UTC"

    with pytest.raises(ValueError):
        get_iana_timezone("Mars/Phobos")

    utc_value = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    local = localize_for_timezone(utc_value, "America/Chicago")
    assert local.tzinfo.key == "America/Chicago"
    assert local.hour == 6


def test_opaque_ids_are_unique_and_external() -> None:
    first = generate_opaque_id("ord_")
    second = generate_opaque_id("ord_")

    assert first.startswith("ord_")
    assert first != second
    assert isinstance(first, str)


def test_money_round_trips_major_and_minor_units() -> None:
    value = Money.from_major(Decimal("19.99"), "USD")
    assert value.amount == 1999
    assert value.currency == "USD"
    assert value.to_major() == Decimal("19.99")
    assert value + Money.zero("USD") == value
    assert value - Money.zero("USD") == value

    with pytest.raises(MoneyError):
        Money.from_major("NaN", "USD")

    with pytest.raises(MoneyError):
        Money(100, "US")

    with pytest.raises(MoneyError):
        Money(100, "ZZZ")

    assert Money.from_major("125", "jpy") == Money(125, "JPY")
    assert Money.from_major("1.234", "KWD") == Money(1234, "KWD")

    with pytest.raises(TypeError):
        Money(True, "USD")
