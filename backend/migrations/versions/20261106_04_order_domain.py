"""Create order, payment, and order status tables.

Revision ID: 20261106_04
Revises: 20261106_03
Create Date: 2026-11-16
"""

import sqlalchemy as sa
from alembic import op

revision = "20261106_04"
down_revision = "20261106_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.String(length=128), nullable=True),
        sa.Column("guest_reference", sa.String(length=128), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("location_id", sa.String(length=128), nullable=False),
        sa.Column("fulfillment_method", sa.String(length=32), nullable=False),
        sa.Column("table_id", sa.String(length=128), nullable=True),
        sa.Column("requested_fulfillment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_fulfillment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_address", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("subtotal_minor", sa.Integer(), nullable=False),
        sa.Column("discount_minor", sa.Integer(), nullable=False),
        sa.Column("tax_minor", sa.Integer(), nullable=False),
        sa.Column("fees_minor", sa.Integer(), nullable=False),
        sa.Column("tip_minor", sa.Integer(), nullable=False),
        sa.Column("total_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("estimate_minutes", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending_payment','accepted','preparing','ready_for_pickup',"
            "'out_for_delivery','fulfilled','cancelled')",
            name="ck_orders_status",
        ),
        sa.CheckConstraint(
            "fulfillment_method IN ('pickup','delivery','dine_in')",
            name="ck_orders_fulfillment_method",
        ),
        sa.CheckConstraint(
            "location_id IS NOT NULL AND length(trim(location_id)) > 0",
            name="ck_orders_location_present",
        ),
        sa.CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_orders_currency_format",
        ),
        sa.CheckConstraint("subtotal_minor >= 0", name="ck_orders_subtotal_nonnegative"),
        sa.CheckConstraint("discount_minor >= 0", name="ck_orders_discount_nonnegative"),
        sa.CheckConstraint("tax_minor >= 0", name="ck_orders_tax_nonnegative"),
        sa.CheckConstraint("fees_minor >= 0", name="ck_orders_fees_nonnegative"),
        sa.CheckConstraint("tip_minor >= 0", name="ck_orders_tip_nonnegative"),
        sa.CheckConstraint("total_minor >= 0", name="ck_orders_total_nonnegative"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "order_items",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("menu_item_id", sa.String(length=128), nullable=False),
        sa.Column("item_name", sa.String(length=200), nullable=False),
        sa.Column("item_price_minor", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("selected_options", sa.JSON(), nullable=False),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("line_total_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("ingredient_use_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        sa.CheckConstraint(
            "item_price_minor >= 0", name="ck_order_items_price_nonnegative"
        ),
        sa.CheckConstraint(
            "line_total_minor >= 0", name="ck_order_items_line_total_nonnegative"
        ),
        sa.CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_order_items_currency_format",
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("provider_payment_reference", sa.String(length=128), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_metadata", sa.JSON(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('requires_action','authorized','paid','failed','refunded',"
            "'partially_refunded')",
            name="ck_payments_status",
        ),
        sa.CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_payments_currency_format",
        ),
        sa.CheckConstraint("amount_minor >= 0", name="ck_payments_amount_nonnegative"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "order_status_updates",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("estimate_minutes", sa.Integer(), nullable=True),
        sa.Column("customer_visible", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_status IN ('pending_payment','accepted','preparing',"
            "'ready_for_pickup','out_for_delivery','fulfilled','cancelled')",
            name="ck_order_status_updates_previous_status",
        ),
        sa.CheckConstraint(
            "new_status IN ('pending_payment','accepted','preparing','ready_for_pickup',"
            "'out_for_delivery','fulfilled','cancelled')",
            name="ck_order_status_updates_new_status",
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("order_status_updates")
    op.drop_table("payments")
    op.drop_table("order_items")
    op.drop_table("orders")
