"""Send a message through an idempotent email/SMS provider gateway."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .base import DeliveryRecord, MessageRequest, MessagingAdapter


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class WebhookMessagingAdapter(MessagingAdapter):
    def __init__(self, url: str, *, token: str = "") -> None:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
            raise ValueError("Messaging webhook must be an HTTP(S) URL without credentials.")
        self._url = url
        self._token = token
        self._opener = build_opener(_NoRedirect())

    @property
    def provider_name(self) -> str:
        return "messaging_webhook"

    def send(self, message: MessageRequest) -> DeliveryRecord:
        key = message.canonical_key()
        payload = {
            "channel": message.channel,
            "destination": message.destination,
            "subject": message.subject,
            "body": message.body,
        }
        headers = {"Content-Type": "application/json", "Idempotency-Key": key}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        delivery = DeliveryRecord(
            id=key,
            order_id=message.order_id,
            event_type=str(message.metadata["event_type"]),
            channel=message.channel,
            destination=message.destination,
            attempts=1,
            dedupe_key=key,
        )
        try:
            with self._opener.open(
                Request(self._url, data=json.dumps(payload).encode(), headers=headers), timeout=5
            ) as response:
                reference = response.headers.get("X-Message-Id")
                delivery.mark_sent(provider_reference=reference[:255] if reference else None)
        except HTTPError as exc:
            retryable = exc.code in {408, 429} or exc.code >= 500
            delivery.mark_failed(error="retryable" if retryable else "rejected")
            exc.close()
        except (OSError, URLError):
            delivery.mark_failed(error="retryable")
        return delivery
