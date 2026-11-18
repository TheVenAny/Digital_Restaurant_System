"""Create the order_status_updates table used by the OrderStatusUpdate model.

The original orders-domain migration created a legacy ``order_status_history``
table that the ORM never used; the application model maps to
``order_status_updates``, so order status transitions (payment acceptance,
kitchen updates) failed on PostgreSQL. This migration adds the table the
application actually writes to.

Revision ID: 20261118_01
Revises: 20261116_01
Create Date: 2026-11-18
"""

import sqlalchemy as sa
from alembic import op

revision = "20261118_01"
down_revision = "20261116_01"
branch_labels = None
depends_on = None

_STATUS_VALUES = (
    "'pending_payment','accepted','preparing','ready_for_pickup',"
    "'out_for_delivery','fulfilled','cancelled'"
)


def upgrade() -> None:
    op.create_table(
        "order_status_updates",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column(
            "source",
            sa.String(length=32),
            nullable=False,
            server_default="system",
        ),
        sa.Column("estimate_minutes", sa.Integer(), nullable=True),
        sa.Column(
            "customer_visible",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"previous_status IN ({_STATUS_VALUES})",
            name="ck_order_status_updates_previous_status",
        ),
        sa.CheckConstraint(
            f"new_status IN ({_STATUS_VALUES})",
            name="ck_order_status_updates_new_status",
        ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_order_status_updates_order_id", "order_status_updates", ["order_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_order_status_updates_order_id")
    op.drop_table("order_status_updates")
