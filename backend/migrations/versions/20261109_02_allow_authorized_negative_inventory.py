"""Allow explicitly authorized inventory adjustments below zero.

Revision ID: 20261109_02
Revises: 20261109_01
Create Date: 2026-11-09
"""

from alembic import op

revision = "20261109_02"
down_revision = "20261109_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("inventory_balances") as batch_op:
        batch_op.drop_constraint("ck_inventory_balances_nonnegative", type_="check")


def downgrade() -> None:
    with op.batch_alter_table("inventory_balances") as batch_op:
        batch_op.create_check_constraint(
            "ck_inventory_balances_nonnegative", "quantity >= 0"
        )
