from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.db.base import Base
from app.db.config import database_url
from app.domain import locations as _location_models
from app.domain import menu as _menu_models
from app.domain import dining as _dining_models
from app.domain.inventory import models as _inventory_models
from app.domain.orders import models as _order_models
from app.domain.orders import notifications as _order_notification_models
from app.domain.orders import webhooks as _payment_webhook_models
from app.domain.staff import models as _staff_models
from app.events import models as _event_models

config = context.config
_ = (
    _location_models,
    _menu_models,
    _dining_models,
    _inventory_models,
    _order_models,
    _order_notification_models,
    _payment_webhook_models,
    _staff_models,
    _event_models,
)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
