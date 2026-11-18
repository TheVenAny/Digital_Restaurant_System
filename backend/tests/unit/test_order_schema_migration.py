from __future__ import annotations

from importlib import import_module

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text


def test_order_schema_migration_preserves_existing_items_and_allows_new_items() -> None:
    migration = import_module("migrations.versions.20261118_03_order_item_schema")
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        for statement in (
            "CREATE TABLE orders (id TEXT PRIMARY KEY, created_at TIMESTAMP NOT NULL, updated_at TIMESTAMP NOT NULL)",
            "CREATE TABLE menu_items (id TEXT PRIMARY KEY, name TEXT NOT NULL)",
            """CREATE TABLE order_items (
                id TEXT PRIMARY KEY, order_id TEXT NOT NULL, menu_item_id TEXT NOT NULL,
                unit_price_minor INTEGER NOT NULL, total_price_minor INTEGER NOT NULL,
                item_name TEXT, item_price_minor INTEGER NOT NULL DEFAULT 0,
                line_total_minor INTEGER NOT NULL DEFAULT 0
            )""",
            """CREATE TABLE payments (
                id TEXT PRIMARY KEY, provider_reference TEXT, provider_payment_reference TEXT,
                idempotency_key TEXT NOT NULL
            )""",
            "INSERT INTO orders VALUES ('order-1', '2026-01-01', '2026-01-02')",
            "INSERT INTO menu_items VALUES ('meal-1', 'Meal')",
            "INSERT INTO order_items (id, order_id, menu_item_id, unit_price_minor, total_price_minor) VALUES ('item-1', 'order-1', 'meal-1', 500, 1000)",
            "INSERT INTO payments VALUES ('payment-1', 'provider-1', NULL, 'key-1')",
        ):
            connection.execute(text(statement))

        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        item = connection.execute(
            text("SELECT item_name, item_price_minor, line_total_minor, ingredient_use_snapshot, created_at, updated_at FROM order_items")
        ).one()
        assert item == ("Meal", 500, 1000, "[]", "2026-01-01", "2026-01-02")
        assert connection.scalar(text("SELECT provider_payment_reference FROM payments")) == "provider-1"
        connection.execute(
            text("""INSERT INTO order_items
                (id, order_id, menu_item_id, item_name, item_price_minor, line_total_minor, created_at, updated_at)
                VALUES ('item-2', 'order-1', 'meal-1', 'Meal', 600, 600, '2026-01-01', '2026-01-01')""")
        )

        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert connection.execute(
            text("SELECT unit_price_minor, total_price_minor FROM order_items WHERE id = 'item-2'")
        ).one() == (600, 600)
    engine.dispose()
