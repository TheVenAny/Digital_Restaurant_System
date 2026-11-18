"""Reconcile legacy order tables with the current order models.

Revision ID: 20261118_03
Revises: 20261118_02
"""

import sqlalchemy as sa
from alembic import op

revision = "20261118_03"
down_revision = "20261118_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "order_items",
        sa.Column("ingredient_use_snapshot", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column("order_items", sa.Column("created_at", sa.DateTime(timezone=True)))
    op.add_column("order_items", sa.Column("updated_at", sa.DateTime(timezone=True)))
    op.add_column("payments", sa.Column("provider_metadata", sa.JSON(), nullable=True))

    op.execute(
        """
        UPDATE order_items
        SET item_name = COALESCE(
                item_name,
                (SELECT name FROM menu_items WHERE menu_items.id = order_items.menu_item_id),
                menu_item_id
            ),
            item_price_minor = CASE
                WHEN item_price_minor = 0 AND unit_price_minor <> 0 THEN unit_price_minor
                ELSE item_price_minor END,
            line_total_minor = CASE
                WHEN line_total_minor = 0 AND total_price_minor <> 0 THEN total_price_minor
                ELSE line_total_minor END,
            created_at = (SELECT created_at FROM orders WHERE orders.id = order_items.order_id),
            updated_at = (SELECT updated_at FROM orders WHERE orders.id = order_items.order_id)
        """
    )
    op.execute(
        """
        UPDATE payments SET provider_payment_reference = provider_reference
        WHERE provider_payment_reference IS NULL AND provider_reference IS NOT NULL
        """
    )

    with op.batch_alter_table("order_items") as batch:
        batch.alter_column("unit_price_minor", existing_type=sa.Integer(), nullable=True)
        batch.alter_column("total_price_minor", existing_type=sa.Integer(), nullable=True)
        batch.alter_column("item_name", existing_type=sa.String(255), nullable=False)
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), nullable=False)
    with op.batch_alter_table("payments") as batch:
        batch.alter_column("idempotency_key", existing_type=sa.String(128), nullable=True)


def downgrade() -> None:
    op.execute(
        """
        UPDATE order_items
        SET unit_price_minor = item_price_minor, total_price_minor = line_total_minor
        """
    )
    with op.batch_alter_table("order_items") as batch:
        batch.alter_column("unit_price_minor", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("total_price_minor", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("item_name", existing_type=sa.String(255), nullable=True)
        batch.drop_column("ingredient_use_snapshot")
        batch.drop_column("created_at")
        batch.drop_column("updated_at")
    with op.batch_alter_table("payments") as batch:
        batch.alter_column("idempotency_key", existing_type=sa.String(128), nullable=False)
        batch.drop_column("provider_metadata")
