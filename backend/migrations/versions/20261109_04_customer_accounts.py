"""Create customer account tables (customers, preferences, notification preferences).

Revision ID: 20261109_04
Revises: 20261109_03
Create Date: 2026-11-09
"""

import sqlalchemy as sa
from alembic import op

revision = "20261109_04"
down_revision = "20261109_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("display_name", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_customers_email"),
        sa.UniqueConstraint("phone", name="uq_customers_phone"),
    )

    op.create_table(
        "customer_preferences",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.String(length=128), nullable=False),
        sa.Column("preference_key", sa.String(length=255), nullable=False),
        sa.Column("preference_value", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customer_preferences_customer_id", "customer_preferences", ["customer_id"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.String(length=128), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("verified_destination", sa.String(length=255), nullable=False),
        sa.Column("consent_state", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_preferences_customer_id", "notification_preferences", ["customer_id"])


def downgrade() -> None:
    op.drop_index("ix_notification_preferences_customer_id", "notification_preferences")
    op.drop_table("notification_preferences")
    op.drop_index("ix_customer_preferences_customer_id", "customer_preferences")
    op.drop_table("customer_preferences")
    op.drop_table("customers")
