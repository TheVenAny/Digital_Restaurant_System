"""Add per-order notification consent and durable delivery jobs."""

import sqlalchemy as sa
from alembic import op

revision = "20261126_02"
down_revision = "20261126_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "order_notification_consents",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("order_id", sa.String(128), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel", sa.String(8), nullable=False),
        sa.Column("destination", sa.String(254), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("order_id", "channel"),
    )
    op.create_table(
        "order_notification_jobs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("order_id", sa.String(128), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("consent_id", sa.String(64), nullable=False),
        sa.Column("channel", sa.String(8), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("provider_reference", sa.String(255)),
        sa.Column("last_error", sa.String(32)),
        sa.UniqueConstraint("consent_id", "event_type"),
    )
    op.create_index("ix_order_notification_jobs_due", "order_notification_jobs", ["status", "next_attempt_at"])
    op.create_index("ix_order_notification_jobs_order_id", "order_notification_jobs", ["order_id"])


def downgrade() -> None:
    op.drop_table("order_notification_jobs")
    op.drop_table("order_notification_consents")
