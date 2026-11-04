"""Create durable event ledger and outbox tables.

Revision ID: 20261104_01
Revises:
Create Date: 2026-11-04
"""

import sqlalchemy as sa
from alembic import op

revision = "20261104_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_records",
        sa.Column("sequence", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("resource_kind", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=False),
        sa.Column("location_id", sa.String(length=128), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("sequence"),
    )
    op.create_index("ix_event_records_event_id", "event_records", ["event_id"], unique=True)
    op.create_index(
        "ix_event_records_event_type", "event_records", ["event_type"], unique=False
    )
    op.create_index(
        "ix_event_records_resource_sequence",
        "event_records",
        ["resource_kind", "resource_id", "sequence"],
        unique=False,
    )
    op.create_index(
        "ix_event_records_location_sequence",
        "event_records",
        ["location_id", "sequence"],
        unique=False,
    )
    op.create_table(
        "outbox_records",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=1000), nullable=True),
        sa.ForeignKeyConstraint(
            ["event_id"], ["event_records.event_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_outbox_records_event_id", "outbox_records", ["event_id"], unique=True
    )
    op.create_index(
        "ix_outbox_records_status", "outbox_records", ["status"], unique=False
    )
    op.create_index(
        "ix_outbox_records_next_attempt_at",
        "outbox_records",
        ["next_attempt_at"],
        unique=False,
    )
    op.create_index(
        "ix_outbox_records_pending",
        "outbox_records",
        ["status", "next_attempt_at", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_outbox_records_pending", table_name="outbox_records")
    op.drop_index("ix_outbox_records_next_attempt_at", table_name="outbox_records")
    op.drop_index("ix_outbox_records_status", table_name="outbox_records")
    op.drop_index("ix_outbox_records_event_id", table_name="outbox_records")
    op.drop_table("outbox_records")
    op.drop_index("ix_event_records_location_sequence", table_name="event_records")
    op.drop_index("ix_event_records_resource_sequence", table_name="event_records")
    op.drop_index("ix_event_records_event_type", table_name="event_records")
    op.drop_index("ix_event_records_event_id", table_name="event_records")
    op.drop_table("event_records")
