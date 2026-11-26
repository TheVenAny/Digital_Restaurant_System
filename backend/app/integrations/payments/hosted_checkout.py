from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4

from app.domain.common import Money

from .base import HostedCheckoutSession, PaymentGateway


class HostedCheckoutGateway(PaymentGateway):
    """Hosted-checkout adapter configured for a single payment provider.

    The implementation intentionally keeps the provider reference and outcome
    metadata in a safe, persistence-friendly shape. It never stores raw card data
    or full payment instruments in the application records.
    """

    def __init__(
        self,
        *,
        provider: str = "stripe",
        api_key: str | None = None,
        webhook_secret: str | None = None,
        base_url: str = "https://checkout.example.invalid",
        default_currency: str = "USD",
    ) -> None:
        self._provider = (provider or "stripe").strip() or "stripe"
        self._api_key = api_key.strip() if isinstance(api_key, str) else api_key
        self._webhook_secret = (
            webhook_secret.strip() if isinstance(webhook_secret, str) else webhook_secret
        )
        self._base_url = (base_url or "https://checkout.example.invalid").rstrip("/")
        self._default_currency = self._normalize_currency(default_currency)
        self._mock_mode = not bool(self._api_key)

    @property
    def provider_name(self) -> str:
        return self._provider

    @staticmethod
    def _normalize_currency(currency: str | None) -> str:
        return Money._normalize_currency(currency or "USD")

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
        normalized_currency = self._normalize_currency(currency)
        normalized_amount = int(amount_minor)
        if normalized_amount < 0:
            raise ValueError("Payment amount_minor cannot be negative.")
        if not order_id or not str(order_id).strip():
            raise ValueError("order_id is required to start a hosted checkout session.")

        provider_reference = f"{self.provider_name}_{uuid4().hex}"
        session_metadata = {
            "order_id": order_id,
            "amount_minor": normalized_amount,
            "currency": normalized_currency,
            **self.sanitize_metadata(dict(metadata or {})),
        }
        if customer_email:
            session_metadata["customer_email"] = customer_email

        if self._mock_mode:
            session_url = self._build_mock_checkout_url(
                order_id=order_id,
                provider_reference=provider_reference,
                success_url=success_url,
                cancel_url=cancel_url,
            )
            return HostedCheckoutSession(
                provider=self.provider_name,
                provider_reference=provider_reference,
                checkout_url=session_url,
                amount_minor=normalized_amount,
                currency=normalized_currency,
                status="pending",
                provider_metadata={
                    "mode": "mock",
                    "order_id": order_id,
                    **session_metadata,
                },
            )

        try:
            import stripe  # type: ignore
        except ImportError as exc:  # pragma: no cover - packaging error
            raise RuntimeError(
                "The Stripe SDK is not installed. Install the provider library or use mock mode."
            ) from exc

        try:
            session = stripe.checkout.Session.create(
                api_key=self._api_key,
                payment_method_types=["card"],
                mode="payment",
                line_items=[
                    {
                        "price_data": {
                            "currency": normalized_currency.lower(),
                            "product_data": {"name": f"Order {order_id}"},
                            "unit_amount": normalized_amount,
                        },
                        "quantity": 1,
                    }
                ],
                success_url=success_url or f"{self._base_url}/success?order_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=cancel_url or f"{self._base_url}/cancel?order_id={order_id}",
                customer_email=customer_email,
                metadata=session_metadata,
            )
        except stripe.StripeError as exc:
            raise RuntimeError("The payment provider could not create a checkout session.") from exc
        return HostedCheckoutSession(
            provider=self.provider_name,
            provider_reference=session.id,
            checkout_url=session.url,
            amount_minor=normalized_amount,
            currency=normalized_currency,
            status="pending",
            provider_metadata={
                "mode": "live" if getattr(session, "livemode", False) else "test",
                "session_id": session.id,
                "payment_status": getattr(session, "payment_status", "pending"),
                **self.sanitize_metadata(session_metadata),
            },
        )

    def verify_webhook(
        self,
        payload: str | bytes,
        signature: str | None,
    ) -> dict[str, Any]:
        payload_bytes = payload.encode("utf-8") if isinstance(payload, str) else payload
        if not self._webhook_secret:
            raise ValueError("Payment webhook verification is not configured.")

        if not signature:
            raise ValueError("Webhook signature is required.")

        parsed_signature = self._parse_signature(signature)
        if self.provider_name == "stripe":
            if parsed_signature.get("timestamp") is None:
                raise ValueError("Stripe webhook signature timestamp is required.")
            try:
                timestamp = int(parsed_signature["timestamp"])
            except ValueError as exc:
                raise ValueError("Webhook signature timestamp is invalid.") from exc
            if abs(time.time() - timestamp) > 300:
                raise ValueError("Webhook signature timestamp is outside the allowed window.")
            signed_payload = str(timestamp).encode("ascii") + b"." + payload_bytes
        else:
            signed_payload = payload_bytes
        expected = hmac.new(
            self._webhook_secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()
        if not any(
            hmac.compare_digest(expected, candidate)
            for candidate in parsed_signature["signatures"]
        ):
            raise ValueError("Webhook signature verification failed.")
        return self._decode_event(payload_bytes)

    def normalize_outcome(self, event: Mapping[str, Any]) -> dict[str, Any]:
        event_map = dict(event)
        object_data = event_map.get("data", {}).get("object", {}) if isinstance(event_map.get("data"), Mapping) else {}
        payment_object = object_data if isinstance(object_data, Mapping) else {}

        provider_reference = str(
            payment_object.get("id")
            or payment_object.get("payment_intent")
            or payment_object.get("checkout_session_id")
            or "unknown"
        )
        raw_amount = next(
            (
                payment_object[key]
                for key in ("amount_total", "amount", "amount_paid", "amount_received")
                if payment_object.get(key) is not None
            ),
            None,
        )
        if isinstance(raw_amount, bool) or not isinstance(raw_amount, int):
            raise TypeError("Payment event amount must be an integer.")
        amount_minor = raw_amount
        currency = str(payment_object.get("currency") or self._default_currency or "USD").upper()
        event_type = str(event_map.get("type") or "unknown").lower()
        if event_type in {
            "checkout.session.async_payment_succeeded",
            "checkout.session.completed",
            "payment_intent.succeeded",
        } and (
            event_type != "checkout.session.completed"
            or payment_object.get("payment_status") == "paid"
        ):
            status = "paid"
        elif event_type in {
            "checkout.session.async_payment_failed",
            "checkout.session.expired",
            "payment_intent.canceled",
            "payment_intent.payment_failed",
        }:
            status = "failed"
        else:
            status = "requires_action"

        return {
            "provider": self.provider_name,
            "provider_payment_reference": provider_reference,
            "amount_minor": amount_minor,
            "currency": self._normalize_currency(currency),
            "status": status,
            "provider_metadata": self.sanitize_metadata(
                {
                    "event_type": event_type,
                    "event_id": event_map.get("id"),
                    "payment_status": payment_object.get("payment_status"),
                    "metadata": payment_object.get("metadata"),
                    "object": payment_object.get("object"),
                    "mode": payment_object.get("mode"),
                }
            ),
        }

    @staticmethod
    def _decode_event(payload: bytes) -> dict[str, Any]:
        if not payload:
            raise ValueError("Webhook payload is empty.")
        try:
            return json.loads(payload.decode("utf-8"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Webhook payload is not valid JSON.") from exc

    @staticmethod
    def _parse_signature(signature: str) -> dict[str, Any]:
        values: list[str] = []
        timestamp: str | None = None
        for part in signature.split(","):
            piece = part.strip()
            if not piece:
                continue
            if piece.startswith("v1="):
                values.append(piece[3:])
            elif piece.startswith("t="):
                timestamp = piece[2:]
        if not values and timestamp is None:
            values.append(signature.strip())
        if timestamp is not None and not values:
            raise ValueError("Webhook signature has no supported digest.")
        return {"timestamp": timestamp, "signatures": values}

    def _build_mock_checkout_url(
        self,
        *,
        order_id: str,
        provider_reference: str,
        success_url: str | None,
        cancel_url: str | None,
    ) -> str:
        params = {
            "order_id": order_id,
            "provider": self.provider_name,
            "provider_reference": provider_reference,
            "status": "pending",
        }
        if success_url:
            params["success_url"] = success_url
        if cancel_url:
            params["cancel_url"] = cancel_url
        return f"{self._base_url}/checkout?{urlencode(params)}"


class StripeHostedCheckoutGateway(HostedCheckoutGateway):
    """Compatibility alias for the default v1 processor choice."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        webhook_secret: str | None = None,
        base_url: str = "https://checkout.example.invalid",
        default_currency: str = "USD",
    ) -> None:
        super().__init__(
            provider="stripe",
            api_key=api_key,
            webhook_secret=webhook_secret,
            base_url=base_url,
            default_currency=default_currency,
        )


def get_payment_gateway(
    *,
    provider: str = "stripe",
    api_key: str | None = None,
    webhook_secret: str | None = None,
    base_url: str = "https://checkout.example.invalid",
    default_currency: str = "USD",
) -> HostedCheckoutGateway:
    """Factory returning the configured hosted-checkout gateway for the selected provider."""
    if provider == "stripe":
        return StripeHostedCheckoutGateway(
            api_key=api_key,
            webhook_secret=webhook_secret,
            base_url=base_url,
            default_currency=default_currency,
        )
    return HostedCheckoutGateway(
        provider=provider,
        api_key=api_key,
        webhook_secret=webhook_secret,
        base_url=base_url,
        default_currency=default_currency,
    )
