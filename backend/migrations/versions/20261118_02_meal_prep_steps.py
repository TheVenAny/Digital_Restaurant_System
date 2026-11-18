"""Create the meal_prep_steps table used to track every meal's preparation.

Each order item (meal purchase) is tracked through four kitchen steps —
Gathering ingredients, Preparing meal, Finishing up, Packaging meal —
with per-meal estimated durations and scheduled completion times.

Revision ID: 20261118_02
Revises: 20261118_01
Create Date: 2026-11-18
"""

import sqlalchemy as sa
from alembic import op

revision = "20261118_02"
down_revision = "20261118_01"
branch_labels = None
depends_on = None

_STEP_VALUES = (
    "'Gathering ingredients','Preparing meal','Finishing up','Packaging meal'"
)


def upgrade() -> None:
    op.create_table(
        "meal_prep_steps",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("order_item_id", sa.String(length=128), nullable=False),
        sa.Column("step_name", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "estimated_completion_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "sequence >= 0", name="ck_meal_prep_steps_sequence_nonnegative"
        ),
        sa.CheckConstraint(
            "estimated_minutes > 0",
            name="ck_meal_prep_steps_estimated_minutes_positive",
        ),
        sa.CheckConstraint(
            f"step_name IN ({_STEP_VALUES})",
            name="ck_meal_prep_steps_step_name",
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"], ["order_items.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_meal_prep_steps_order_item_id", "meal_prep_steps", ["order_item_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_meal_prep_steps_order_item_id")
    op.drop_table("meal_prep_steps")
