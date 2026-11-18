"""Create orders domain tables (orders, order_items, payments, status_history).

Revision ID: 20261108_01_orders_domain
Revises: 20261106_03
Create Date: 2026-11-08
"""

import sqlalchemy as sa
from alembic import op

revision = "20261108_01_orders_domain"
down_revision = "20261106_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create orders table
    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.String(length=128), nullable=True),
        sa.Column("guest_reference", sa.String(length=200), nullable=True),
        sa.Column("location_id", sa.String(length=128), nullable=False),
        sa.Column("fulfillment_method", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("requested_fulfillment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_fulfillment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_address", sa.String(length=500), nullable=True),
        sa.Column("delivery_latitude", sa.Float(), nullable=True),
        sa.Column("delivery_longitude", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("subtotal_minor", sa.Integer(), nullable=False),
        sa.Column("tax_minor", sa.Integer(), nullable=False),
        sa.Column("total_minor", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fulfillment_method IN ('pickup', 'delivery', 'dine_in')",
            name="ck_orders_fulfillment_method",
        ),
        sa.CheckConstraint(
            "status IN ('pending_payment', 'accepted', 'preparing', 'ready_for_pickup', 'out_for_delivery', 'fulfilled', 'cancelled')",
            name="ck_orders_status",
        ),
        sa.CheckConstraint(
            "(delivery_latitude IS NULL AND delivery_longitude IS NULL) OR "
            "(delivery_latitude IS NOT NULL AND delivery_longitude IS NOT NULL)",
            name="ck_orders_delivery_coordinates_pair",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create order_items table
    op.create_table(
        "order_items",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("menu_item_id", sa.String(length=128), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_minor", sa.Integer(), nullable=False),
        sa.Column("total_price_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("selected_options", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("quantity > 0", name="ck_order_items_positive_quantity"),
        sa.CheckConstraint("unit_price_minor >= 0", name="ck_order_items_nonnegative_price"),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create payments table
    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("provider_reference", sa.String(length=256), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('requires_action', 'authorized', 'paid', 'failed', 'refunded')",
            name="ck_payments_status",
        ),
        sa.CheckConstraint("amount_minor >= 0", name="ck_payments_nonnegative_amount"),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create status_history table for order lifecycle tracking
    op.create_table(
        "order_status_history",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending_payment', 'accepted', 'preparing', 'ready_for_pickup', 'out_for_delivery', 'fulfilled', 'cancelled')",
            name="ck_order_status_history_status",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create indices for common queries
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_index("ix_orders_guest_reference", "orders", ["guest_reference"])
    op.create_index("ix_orders_location_id", "orders", ["location_id"])
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index("ix_payments_provider_reference", "payments", ["provider_reference"])
    op.create_index("ix_order_status_history_order_id", "order_status_history", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_order_status_history_order_id")
    op.drop_index("ix_payments_provider_reference")
    op.drop_index("ix_payments_order_id")
    op.drop_index("ix_order_items_order_id")
    op.drop_index("ix_orders_status")
    op.drop_index("ix_orders_location_id")
    op.drop_index("ix_orders_guest_reference")
    op.drop_index("ix_orders_customer_id")
    
    op.drop_table("order_status_history")
    op.drop_table("payments")
    op.drop_table("order_items")
    op.drop_table("orders")
