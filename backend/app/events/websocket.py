from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.auth.jwt import AuthIdentity, JwtSettings, decode_access_token, order_events_settings
from app.events.outbox import DEFAULT_EVENT_STORE, EventEnvelope, ReplayUnavailable

logger = logging.getLogger("restaurant.events")

SubscriptionAuthorizer = Callable[
    [AuthIdentity, str, str, str | None],
    bool | Awaitable[bool],
]


@dataclass(slots=True)
class Subscription:
    subscription_id: str
    request_id: str
    resource_kind: str
    resource_id: str
    location_id: str | None
    after_event_id: str | None
    identity: AuthIdentity
    websocket: WebSocket
    authorizer: SubscriptionAuthorizer


class SubscriptionError(ValueError):
    """Raised when a requested subscription is invalid or not allowed."""


class WebSocketSubscriptionManager:
    """Manage authenticated, resource-scoped WebSocket event subscriptions."""

    supported_kinds = frozenset(
        {"order", "staff_queue", "service_requests", "location_operations"}
    )
    location_scoped_kinds = frozenset(
        {"staff_queue", "service_requests", "location_operations"}
    )

    def __init__(self) -> None:
        self._subscriptions: dict[str, Subscription] = {}

    async def subscribe(
        self,
        websocket: WebSocket,
        identity: AuthIdentity,
        message: dict[str, Any],
        *,
        authorizer: SubscriptionAuthorizer | None,
    ) -> dict[str, Any]:
        if authorizer is None:
            raise SubscriptionError("Subscription authorization is not configured.")

        resource = message.get("resource")
        if not isinstance(resource, dict):
            raise SubscriptionError("A resource payload is required for subscriptions.")

        resource_kind = resource.get("kind")
        resource_id = resource.get("id")
        if not isinstance(resource_kind, str) or resource_kind not in self.supported_kinds:
            raise SubscriptionError("Unsupported resource kind for subscription.")
        if not isinstance(resource_id, str) or not resource_id.strip():
            raise SubscriptionError("A resource identifier is required for subscriptions.")
        resource_id = resource_id.strip()

        location_id = resource.get("locationId")
        if location_id is not None and (
            not isinstance(location_id, str) or not location_id.strip()
        ):
            raise SubscriptionError("locationId must be a non-empty string when supplied.")
        if resource_kind in self.location_scoped_kinds:
            location_id = location_id or resource_id
        elif location_id is not None:
            location_id = location_id.strip()

        try:
            authorized = await self._authorize(
                authorizer, identity, resource_kind, resource_id, location_id
            )
        except Exception as exc:
            logger.exception(
                "websocket_subscription_authorization_failed",
                extra={"resource_kind": resource_kind, "resource_id": resource_id},
            )
            raise SubscriptionError("Subscription authorization is unavailable.") from exc
        if not authorized:
            raise SubscriptionError("The requested subscription is not authorized.")

        request_id = message.get("requestId")
        if not isinstance(request_id, str) or not request_id.strip():
            raise SubscriptionError("A non-empty requestId is required.")
        request_id = request_id.strip()
        after_event_id = message.get("afterEventId")
        if after_event_id is not None and (
            not isinstance(after_event_id, str) or not after_event_id.strip()
        ):
            raise SubscriptionError("afterEventId must be a non-empty event identifier.")

        subscription_id = uuid4().hex
        self._subscriptions[subscription_id] = Subscription(
            subscription_id=subscription_id,
            request_id=request_id,
            resource_kind=resource_kind,
            resource_id=resource_id,
            location_id=location_id,
            after_event_id=after_event_id,
            identity=identity,
            websocket=websocket,
            authorizer=authorizer,
        )
        return {
            "type": "subscribed",
            "requestId": request_id,
            "subscriptionId": subscription_id,
            "resource": {
                "kind": resource_kind,
                "id": resource_id,
                **({"locationId": location_id} if location_id else {}),
            },
        }

    async def unsubscribe(
        self, subscription_id: str, websocket: WebSocket
    ) -> bool:
        subscription = self._subscriptions.get(subscription_id)
        if subscription is None or subscription.websocket is not websocket:
            return False
        self._subscriptions.pop(subscription_id)
        return True

    def matches_subscription(self, subscription_id: str, envelope: EventEnvelope) -> bool:
        subscription = self._subscriptions.get(subscription_id)
        return subscription is not None and self._matches(subscription, envelope)

    async def broadcast(self, envelope: EventEnvelope) -> None:
        for subscription in list(self._subscriptions.values()):
            if not self._matches(subscription, envelope):
                continue
            try:
                if not await self.reauthorize(subscription.subscription_id):
                    continue
                await subscription.websocket.send_json(envelope.to_dict())
            except Exception:
                logger.exception(
                    "websocket_event_delivery_failed",
                    extra={"subscription_id": subscription.subscription_id},
                )
                await self._revoke(subscription)

    async def reauthorize(self, subscription_id: str) -> bool:
        subscription = self._subscriptions.get(subscription_id)
        if subscription is None:
            return False
        try:
            authorized = await self._authorize(
                subscription.authorizer,
                subscription.identity,
                subscription.resource_kind,
                subscription.resource_id,
                subscription.location_id,
            )
        except Exception:
            logger.exception(
                "websocket_subscription_reauthorization_failed",
                extra={"subscription_id": subscription.subscription_id},
            )
            authorized = False
        if not authorized:
            await self._revoke(subscription)
        return authorized

    async def reauthorize_websocket(self, websocket: WebSocket) -> bool:
        subscriptions = [
            subscription
            for subscription in self._subscriptions.values()
            if subscription.websocket is websocket
        ]
        for subscription in subscriptions:
            if not await self.reauthorize(subscription.subscription_id):
                return False
        return True

    async def remove_websocket(self, websocket: WebSocket) -> None:
        subscriptions = [
            subscription
            for subscription in self._subscriptions.values()
            if subscription.websocket is websocket
        ]
        for subscription in subscriptions:
            await self._revoke(subscription)

    async def _revoke(self, subscription: Subscription) -> None:
        self._subscriptions.pop(subscription.subscription_id, None)
        try:
            await subscription.websocket.close(code=1008)
        except Exception:
            logger.exception(
                "websocket_subscription_close_failed",
                extra={"subscription_id": subscription.subscription_id},
            )

    @staticmethod
    async def _authorize(
        authorizer: SubscriptionAuthorizer,
        identity: AuthIdentity,
        resource_kind: str,
        resource_id: str,
        location_id: str | None,
    ) -> bool:
        if identity.claims.get("scope") == "order_events" and (
            resource_kind != "order" or resource_id != identity.subject
        ):
            return False
        expiry = identity.claims.get("exp")
        if isinstance(expiry, (int, float)) and datetime.now(UTC).timestamp() >= expiry:
            return False
        result = authorizer(identity, resource_kind, resource_id, location_id)
        if inspect.isawaitable(result):
            result = await result
        return bool(result)

    @classmethod
    def _matches(cls, subscription: Subscription, envelope: EventEnvelope) -> bool:
        resource = envelope.resource
        if subscription.resource_kind == "order":
            return resource.kind == "order" and resource.id == subscription.resource_id

        if resource.location_id != subscription.location_id:
            return False
        if subscription.resource_kind == "staff_queue":
            return resource.kind == "order" and envelope.event_type.startswith("order.")
        if subscription.resource_kind == "service_requests":
            if not envelope.event_type.startswith(("service_request.", "table.assignment_changed")):
                return False
            recipient_staff_id = envelope.data.get("recipientStaffId")
            return recipient_staff_id is None or recipient_staff_id == subscription.identity.subject
        if subscription.resource_kind == "location_operations":
            return envelope.event_type.startswith(("location.", "inventory.", "menu."))
        return False


DEFAULT_MANAGER = WebSocketSubscriptionManager()
router = APIRouter(tags=["events"])


def _get_identity_from_websocket(websocket: WebSocket) -> AuthIdentity | None:
    token: str | None = None
    authorization = websocket.headers.get("authorization")
    if authorization:
        scheme, separator, value = authorization.partition(" ")
        if separator and scheme.lower() == "bearer":
            token = value.strip()
    if token is None:
        token = websocket.query_params.get("token")
    if not token:
        return None

    try:
        settings = JwtSettings.from_environment()
        try:
            return decode_access_token(token, settings)
        except HTTPException:
            identity = decode_access_token(token, order_events_settings(settings))
    except HTTPException:
        return None
    return identity if identity.claims.get("scope") == "order_events" else None


@router.websocket("/events")
async def events_websocket_endpoint(websocket: WebSocket) -> None:
    identity = _get_identity_from_websocket(websocket)
    if identity is None:
        await websocket.close(code=1008)
        return

    manager = getattr(websocket.app.state, "events_manager", DEFAULT_MANAGER)
    websocket.app.state.events_manager = manager
    await websocket.accept()

    try:
        while True:
            try:
                payload = await asyncio.wait_for(websocket.receive_json(), timeout=30)
            except TimeoutError:
                expiry = identity.claims.get("exp")
                if not isinstance(expiry, (int, float)) or datetime.now(UTC).timestamp() >= expiry:
                    await websocket.close(code=1008)
                    break
                if not await manager.reauthorize_websocket(websocket):
                    break
                continue
            if not isinstance(payload, dict):
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "invalid_message",
                        "message": "Expected a JSON object.",
                    }
                )
                continue

            message_type = payload.get("type")
            if message_type == "subscribe":
                try:
                    response = await manager.subscribe(
                        websocket,
                        identity,
                        payload,
                        authorizer=getattr(websocket.app.state, "authorize_subscription", None),
                    )
                    await websocket.send_json(response)
                    after_event_id = payload.get("afterEventId")
                    if after_event_id is not None:
                        try:
                            session_factory = getattr(
                                websocket.app.state, "event_session_factory", None
                            )
                            if session_factory is None:
                                from app.db.session import SessionLocal

                                session_factory = SessionLocal
                            event_store = getattr(
                                websocket.app.state, "event_store", DEFAULT_EVENT_STORE
                            )
                            with session_factory() as session:
                                replay = event_store.replay(
                                    session,
                                    resource_kind=response["resource"]["kind"],
                                    resource_id=response["resource"]["id"],
                                    location_id=response["resource"].get("locationId"),
                                    after_event_id=after_event_id,
                                )
                            for event in replay:
                                if not manager.matches_subscription(
                                    response["subscriptionId"], event
                                ):
                                    continue
                                if not await manager.reauthorize(response["subscriptionId"]):
                                    break
                                await websocket.send_json(event.to_dict())
                        except ReplayUnavailable as exc:
                            await websocket.send_json(
                                {
                                    "type": "error",
                                    "code": "replay_unavailable",
                                    "requestId": response["requestId"],
                                    "refreshRequired": True,
                                    "message": str(exc),
                                }
                            )
                except SubscriptionError as exc:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "subscription_error",
                            "requestId": payload.get("requestId"),
                            "message": str(exc),
                        }
                    )
            elif message_type == "unsubscribe":
                subscription_id = payload.get("subscriptionId")
                removed = (
                    await manager.unsubscribe(subscription_id, websocket)
                    if isinstance(subscription_id, str) and subscription_id
                    else False
                )
                if removed:
                    await websocket.send_json(
                        {
                            "type": "unsubscribed",
                            "requestId": payload.get("requestId"),
                            "subscriptionId": subscription_id,
                        }
                    )
                else:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "invalid_unsubscribe",
                            "requestId": payload.get("requestId"),
                            "message": "The subscription does not belong to this connection.",
                        }
                    )
            else:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "unsupported_message",
                        "requestId": payload.get("requestId"),
                        "message": "Supported message types are subscribe and unsubscribe.",
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        await manager.remove_websocket(websocket)


__all__ = [
    "DEFAULT_MANAGER",
    "Subscription",
    "SubscriptionAuthorizer",
    "SubscriptionError",
    "WebSocketSubscriptionManager",
    "events_websocket_endpoint",
    "router",
]
