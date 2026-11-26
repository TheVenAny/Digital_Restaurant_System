from __future__ import annotations

import argparse
import asyncio
import logging
import os
import signal
import sys
from typing import Sequence

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.auth.jwt import JwtSettings
from app.integrations.messaging.webhook import WebhookMessagingAdapter
from app.workers.notifications import process_order_notification_jobs, validate_messaging_endpoint
from app.workers.scheduled_orders import process_due_order_jobs

__all__ = ["main", "run_worker"]


def _resolve_log_level(value: str | None) -> int:
    level_name = (value or os.getenv("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, None)
    if not isinstance(level, int):
        raise ValueError(f"Unsupported log level: {value!r}.")
    return level


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Digital Restaurant System worker process")
    parser.add_argument("--app-env", default=os.getenv("APP_ENV", "development"))
    parser.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "INFO"))
    parser.add_argument(
        "--database-url",
        default=os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant",
        ),
    )
    parser.add_argument(
        "--redis-url",
        default=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    )
    parser.add_argument(
        "--interval-seconds",
        type=int,
        default=int(os.getenv("WORKER_INTERVAL_SECONDS", "30")),
    )
    return parser


def _configure_logger(level_name: str) -> logging.Logger:
    logger = logging.getLogger("restaurant.worker")
    logger.setLevel(_resolve_log_level(level_name))
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    logger.addHandler(handler)
    logger.propagate = False
    return logger


async def run_worker(
    *,
    app_env: str,
    database_url: str,
    redis_url: str,
    interval_seconds: int,
    logger: logging.Logger,
) -> None:
    logger.info(
        "worker starting",
        extra={
            "app_env": app_env,
            "database_configured": bool(database_url),
            "redis_configured": bool(redis_url),
            "interval_seconds": interval_seconds,
        },
    )

    messaging_url = os.getenv("MESSAGING_WEBHOOK_URL", "").strip()
    public_api_base = ""
    adapter = None
    if messaging_url:
        try:
            JwtSettings.from_environment()
            endpoint = validate_messaging_endpoint(messaging_url, app_env=app_env)
            public_api_base = validate_messaging_endpoint(
                os.getenv("MESSAGING_PUBLIC_API_BASE_URL", "").strip(), app_env=app_env
            )
            adapter = WebhookMessagingAdapter(endpoint, token=os.getenv("MESSAGING_API_KEY", ""))
        except ValueError as exc:
            logger.error("order notifications disabled: %s", exc)
        except HTTPException:
            logger.error("order notifications disabled: authentication settings are missing")

    engine = create_engine(database_url, pool_pre_ping=True, hide_parameters=True)
    session_factory = sessionmaker(engine, autoflush=False)
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def _request_stop(_signum: int, _frame: object) -> None:
        loop.call_soon_threadsafe(stop.set)

    def _process_scheduled_orders() -> int:
        with session_factory.begin() as db:
            return len(process_due_order_jobs(db))

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _request_stop)
        except (AttributeError, ValueError):
            continue

    try:
        while not stop.is_set():
            try:
                processed = await asyncio.to_thread(_process_scheduled_orders)
                if processed:
                    logger.info("processed %d scheduled order(s)", processed)
            except SQLAlchemyError:
                logger.exception("scheduled order processing failed; retrying on the next poll")
            if adapter is not None:
                try:
                    sent = await asyncio.to_thread(
                        process_order_notification_jobs, session_factory, adapter,
                        public_api_base=public_api_base,
                    )
                    if sent:
                        logger.info("sent %d order notification(s)", sent)
                except SQLAlchemyError:
                    logger.exception("order notification processing failed; retrying on the next poll")
            try:
                await asyncio.wait_for(stop.wait(), timeout=max(interval_seconds, 1))
            except TimeoutError:
                continue
    finally:
        engine.dispose()

    logger.info("worker shutting down")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        logger = _configure_logger(args.log_level)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        asyncio.run(
            run_worker(
                app_env=args.app_env,
                database_url=args.database_url,
                redis_url=args.redis_url,
                interval_seconds=args.interval_seconds,
                logger=logger,
            )
        )
    except KeyboardInterrupt:
        logger.info("worker interrupted")
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
