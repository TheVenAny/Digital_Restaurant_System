from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from sqlalchemy import select, text
from sqlalchemy.orm import Session, aliased

from app.domain.common import utcnow
from app.events.models import EventRecord, OutboxRecord
from app.events.outbox import EventEnvelope

EVENTS_CHANNEL = "restaurant.events"
logger = logging.getLogger("restaurant.events")


class OutboxDispatcher:
    """Relay committed entries in sequence order; PostgreSQL remains authoritative."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        redis_client: Any,
        *,
        batch_size: int = 100,
    ) -> None:
        if batch_size < 1:
            raise ValueError("Outbox batch size must be positive.")
        self.session_factory = session_factory
        self.redis_client = redis_client
        self.batch_size = batch_size

    def dispatch_batch(self) -> int:
        published = 0
        lock_session = self.session_factory()
        locked = False
        try:
            if lock_session.get_bind().dialect.name == "postgresql":
                locked = bool(
                    lock_session.execute(
                        text("SELECT pg_try_advisory_lock(:lock_id)"),
                        {"lock_id": 714829104},
                    )
                    .scalar_one()
                )
                if not locked:
                    return 0

            for _ in range(self.batch_size):
                with self.session_factory() as session:
                    earlier_event = aliased(EventRecord)
                    earlier_outbox = aliased(OutboxRecord)
                    earlier_pending = (
                        select(1)
                        .select_from(earlier_event)
                        .join(
                            earlier_outbox,
                            earlier_outbox.event_id == earlier_event.event_id,
                        )
                        .where(
                            earlier_event.resource_kind == EventRecord.resource_kind,
                            earlier_event.resource_id == EventRecord.resource_id,
                            earlier_event.location_id.is_not_distinct_from(
                                EventRecord.location_id
                            ),
                            earlier_event.sequence < EventRecord.sequence,
                            earlier_outbox.status == "pending",
                        )
                        .exists()
                    )
                    record = session.scalar(
                        select(OutboxRecord)
                        .join(EventRecord, EventRecord.event_id == OutboxRecord.event_id)
                        .where(
                            OutboxRecord.status == "pending",
                            OutboxRecord.next_attempt_at <= utcnow(),
                            ~earlier_pending,
                        )
                        .order_by(EventRecord.sequence.asc())
                        .limit(1)
                        .with_for_update(skip_locked=True, of=OutboxRecord)
                    )
                    if record is None:
                        break
                    event_record = session.scalar(
                        select(EventRecord).where(EventRecord.event_id == record.event_id)
                    )
                    if event_record is None:
                        logger.error("outbox_event_missing", extra={"outbox_id": record.id})
                        record.attempts += 1
                        record.last_error = "Referenced event record is missing."
                        record.next_attempt_at = utcnow() + timedelta(seconds=30)
                        session.commit()
                        continue

                    try:
                        self.redis_client.publish(
                            EVENTS_CHANNEL,
                            json.dumps(
                                event_record.payload, separators=(",", ":"), default=str
                            ),
                        )
                    except Exception as exc:
                        record.attempts += 1
                        delay = min(300, 2 ** min(record.attempts, 8))
                        record.last_error = str(exc)[:1000]
                        record.next_attempt_at = utcnow() + timedelta(seconds=delay)
                        session.commit()
                        logger.exception(
                            "outbox_publish_failed",
                            extra={"outbox_id": record.id, "attempt": record.attempts},
                        )
                        continue

                    record.status = "published"
                    record.attempts += 1
                    record.last_error = None
                    record.published_at = utcnow()
                    session.commit()
                    published += 1
        finally:
            if locked:
                try:
                    lock_session.execute(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": 714829104},
                    )
                    lock_session.commit()
                except Exception:
                    logger.exception("outbox_advisory_unlock_failed")
                    lock_session.invalidate()
            lock_session.close()

        return published


async def redis_event_listener(redis_client: AsyncRedis, manager: Any) -> None:
    """Listen for Redis fan-out and deliver each envelope to local WebSocket clients."""
    while True:
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe(EVENTS_CHANNEL)
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                try:
                    payload = json.loads(message["data"])
                    envelope = EventEnvelope.from_payload(payload)
                except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                    logger.exception("invalid_redis_event")
                    continue
                await manager.broadcast(envelope)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("redis_event_listener_failed")
            await asyncio.sleep(1)
        finally:
            try:
                await pubsub.aclose()
            except Exception:
                logger.exception("redis_event_listener_close_failed")


async def run_event_runtime(app: Any) -> None:
    """Run the outbox dispatcher and Redis subscriber for one API process."""
    from app.db.session import SessionLocal

    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_options = {
        "decode_responses": True,
        "socket_connect_timeout": 5,
    }
    sync_redis = Redis.from_url(redis_url, socket_timeout=5, **redis_options)
    async_redis = AsyncRedis.from_url(redis_url, **redis_options)
    dispatcher = OutboxDispatcher(SessionLocal, sync_redis)
    listener = asyncio.create_task(redis_event_listener(async_redis, app.state.events_manager))

    try:
        while True:
            try:
                await asyncio.to_thread(dispatcher.dispatch_batch)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("outbox_dispatch_failed")
            await asyncio.sleep(0.5)
    finally:
        listener.cancel()
        await asyncio.gather(listener, return_exceptions=True)
        sync_redis.close()
        await async_redis.aclose()


__all__ = ["EVENTS_CHANNEL", "OutboxDispatcher", "redis_event_listener", "run_event_runtime"]
