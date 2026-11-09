"""Create menu_ingredients table to define ingredient consumption by menu items.

Revision ID: 20261109_03
Revises: 20261109_02
Create Date: 2026-11-09
"""

import sqlalchemy as sa
from alembic import op

revision = "20261109_03"
down_revision = "20261109_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "menu_ingredients",
        sa.Column("menu_item_id", sa.String(length=128), nullable=False),
        sa.Column("ingredient_id", sa.String(length=128), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_menu_ingredients_quantity_positive"),
        sa.ForeignKeyConstraint(
            ["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["ingredients.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("menu_item_id", "ingredient_id"),
    )


def downgrade() -> None:
    op.drop_table("menu_ingredients")
