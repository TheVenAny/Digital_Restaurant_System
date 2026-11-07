from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(slots=True, frozen=True)
class HostedCheckoutSession:
    """Provider-backed hosted checkout details suitable for persistence."""

    provider: str
    provider_reference: str
    checkout_url: str | None = None
    amount_minor: int = 0
    currency: str = "USD"
    status: str = "pending"
    provider_metadata: dict[str, Any] = field(default_factory=dict)

    def to_payment_record(self) -> dict[str, Any]:
        """Return the minimal data a persisted payment record should keep."""
        return {
            "provider": self.provider,
            "provider_payment_reference": self.provider_reference,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "status": self.status,
            "provider_metadata": dict(self.provider_metadata),
        }


class PaymentGateway(ABC):
    """Provider abstraction for hosted checkout and webhook processing."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def create_checkout_session(
        self,
        *,
        order_id: str,
        amount_minor: int,
        currency: str = "USD",
        success_url: str | None = None,
        cancel_url: str | None = None,
        customer_email: str | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> HostedCheckoutSession:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook(
        self,
        payload: str | bytes,
        signature: str | None,
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def normalize_outcome(
        self,
        event: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Convert a provider event into provider reference and outcome metadata."""
        raise NotImplementedError

    def sanitize_metadata(self, data: Mapping[str, Any] | None) -> dict[str, Any]:
        """Strip card data and keep only safe provider metadata for persistence."""
        if not data:
            return {}

        def _clean(value: Any) -> Any:
            if isinstance(value, Mapping):
                cleaned: dict[str, Any] = {}
                for key, entry in value.items():
                    key_lower = str(key).lower()
                    if key_lower in {"card", "card_details", "payment_method_details", "payment_method"}:
                        continue
                    if "card" in key_lower or "pan" in key_lower or "cvc" in key_lower:
                        continue
                    cleaned[str(key)] = _clean(entry)
                return cleaned
            if isinstance(value, list):
                return [_clean(item) for item in value]
            return value

        return _clean(dict(data))
