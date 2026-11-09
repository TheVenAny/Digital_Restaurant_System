"""Create reward domain tables (reward_accounts, rewards, reward_ledger_entries).

Revision ID: 20261109_05
Revises: 20261109_04
Create Date: 2026-11-09
"""

import sqlalchemy as sa
from alembic import op

revision = "20261109_05"
down_revision = "20261109_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reward_accounts",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.String(length=128), nullable=False),
        sa.Column("points_balance", sa.Integer(), nullable=False),
        sa.Column("enrollment_state", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", name="uq_reward_accounts_customer_id"),
    )
    op.create_index("ix_reward_accounts_customer_id", "reward_accounts", ["customer_id"])

    op.create_table(
        "rewards",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("eligibility_type", sa.String(length=32), nullable=False),
        sa.Column("value_type", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "reward_ledger_entries",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=True),
        sa.Column("reward_id", sa.String(length=128), nullable=True),
        sa.Column("points_change", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["reward_accounts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reward_id"], ["rewards.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reward_ledger_entries_account_id", "reward_ledger_entries", ["account_id"])
    op.create_index("ix_reward_ledger_entries_order_id", "reward_ledger_entries", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_reward_ledger_entries_order_id", "reward_ledger_entries")
    op.drop_index("ix_reward_ledger_entries_account_id", "reward_ledger_entries")
    op.drop_table("reward_ledger_entries")
    op.drop_table("rewards")
    op.drop_index("ix_reward_accounts_customer_id", "reward_accounts")
    op.drop_table("reward_accounts")
