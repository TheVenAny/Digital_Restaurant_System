"""Add durable provider webhook deduplication.

Revision ID: 20261106_02
Revises: 20261106_01
Create Date: 2026-11-06
"""

import sqlalchemy as sa
from alembic import op

revision = "20261106_02"
down_revision = "20261106_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processed_payment_webhooks",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("provider_event_id", sa.String(length=128), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provider", "provider_event_id", name="uq_payment_webhook_provider_event"
        ),
    )


def downgrade() -> None:
    op.drop_table("processed_payment_webhooks")
