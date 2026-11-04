from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from babel.core import get_global

__all__ = [
    "Money",
    "MoneyError",
    "OpaqueId",
    "ensure_utc",
    "generate_opaque_id",
    "get_iana_timezone",
    "localize_for_timezone",
    "utcnow",
    "utc_isoformat",
]

_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_CURRENCY_CODES = frozenset(get_global("all_currencies"))
_CURRENCY_FRACTIONS = get_global("currency_fractions")


class MoneyError(ValueError):
    """Raised when a money amount violates the platform's invariant."""


class OpaqueId(str):
    """Opaque ID used for externally exposed identifiers."""


def utcnow() -> datetime:
    """Return the current UTC timestamp as a timezone-aware datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime | None) -> datetime:
    """Normalize a datetime to UTC and ensure timezone awareness."""
    if value is None:
        return utcnow()
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def utc_isoformat(value: datetime | None = None) -> str:
    """Serialize a timestamp to RFC 3339 UTC representation."""
    return ensure_utc(value).isoformat().replace("+00:00", "Z")


def get_iana_timezone(name: str) -> ZoneInfo:
    """Validate an IANA time zone identifier and return the corresponding ZoneInfo."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Time zone name is required.")
    normalized = name.strip()
    try:
        return ZoneInfo(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid IANA time zone name: {normalized}") from exc
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown IANA time zone: {normalized}") from exc


def localize_for_timezone(value: datetime, zone_name: str) -> datetime:
    """Convert a UTC value to a location's configured IANA time zone."""
    zone = get_iana_timezone(zone_name)
    return ensure_utc(value).astimezone(zone)


def generate_opaque_id(prefix: str = "") -> OpaqueId:
    """Create a fresh opaque identifier suitable for API and record exposure."""
    token = uuid4().hex
    return OpaqueId(f"{prefix}{token}" if prefix else token)


@dataclass(frozen=True, slots=True)
class Money:
    """Represents a monetary value in minor units with an ISO 4217 currency code."""

    amount: int
    currency: str

    def __post_init__(self) -> None:
        if isinstance(self.amount, bool) or not isinstance(self.amount, int):
            raise TypeError("Money amount must be an integer in minor units.")
        object.__setattr__(self, "currency", self._normalize_currency(self.currency))

    @classmethod
    def from_major(cls, amount: Decimal | int | float | str, currency: str) -> "Money":
        """Convert a major-unit decimal amount into integer minor units."""
        if isinstance(amount, (int, float)):
            decimal_value = Decimal(str(amount))
        elif isinstance(amount, str):
            decimal_value = Decimal(amount)
        elif isinstance(amount, Decimal):
            decimal_value = amount
        else:
            raise TypeError("Money values must be Decimal, int, float, or str.")

        if not decimal_value.is_finite():
            raise MoneyError("Money value must be finite.")

        minor_units = cls._minor_unit_scale(currency)
        factor = Decimal(10) ** minor_units
        rounded = (decimal_value * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return cls(amount=int(rounded), currency=currency)

    @staticmethod
    def _minor_unit_scale(currency: str) -> int:
        code = Money._normalize_currency(currency)
        default = _CURRENCY_FRACTIONS["DEFAULT"]
        return _CURRENCY_FRACTIONS.get(code, default)[0]

    @staticmethod
    def _normalize_currency(currency: str) -> str:
        if not isinstance(currency, str):
            raise TypeError("Currency code must be a string.")
        code = currency.upper()
        if not _CURRENCY_RE.fullmatch(code) or code not in _CURRENCY_CODES:
            raise MoneyError(f"Currency code must be a valid ISO 4217 code: {currency!r}")
        return code

    def to_major(self) -> Decimal:
        """Return the same value as a Decimal in major units."""
        scale = self._minor_unit_scale(self.currency)
        return Decimal(self.amount) / (Decimal(10) ** scale)

    def __add__(self, other: "Money") -> "Money":
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise MoneyError("Cannot add money values with different currencies.")
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise MoneyError("Cannot subtract money values with different currencies.")
        return Money(self.amount - other.amount, self.currency)

    def __str__(self) -> str:
        return f"{self.currency} {self.to_major()}"

    @classmethod
    def zero(cls, currency: str) -> "Money":
        """Create a zero-value money object in the requested currency."""
        return cls(0, currency)


__all__ = [
    "Money",
    "MoneyError",
    "OpaqueId",
    "ensure_utc",
    "generate_opaque_id",
    "get_iana_timezone",
    "localize_for_timezone",
    "utc_isoformat",
    "utcnow",
]
