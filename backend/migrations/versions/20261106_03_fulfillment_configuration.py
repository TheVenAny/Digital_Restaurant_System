"""Add location fulfillment configuration.

Revision ID: 20261106_03
Revises: 20261106_02
Create Date: 2026-11-06
"""

import sqlalchemy as sa
from alembic import op

revision = "20261106_03"
down_revision = "20261106_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "locations",
        sa.Column(
            "service_modes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("""'["pickup"]'"""),
        ),
    )
    op.alter_column("locations", "service_modes", server_default=None)
    op.add_column("locations", sa.Column("hours", sa.JSON(), nullable=True))
    op.add_column(
        "locations",
        sa.Column("delivery_radius_km", sa.Float(), nullable=True),
    )
    op.add_column(
        "locations",
        sa.Column("capacity_per_slot", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "ck_locations_delivery_radius_positive",
        "locations",
        "delivery_radius_km IS NULL OR delivery_radius_km > 0",
    )
    op.create_check_constraint(
        "ck_locations_capacity_per_slot_positive",
        "locations",
        "capacity_per_slot IS NULL OR capacity_per_slot > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_locations_capacity_per_slot_positive",
        "locations",
        type_="check",
    )
    op.drop_constraint(
        "ck_locations_delivery_radius_positive",
        "locations",
        type_="check",
    )
    op.drop_column("locations", "capacity_per_slot")
    op.drop_column("locations", "delivery_radius_km")
    op.drop_column("locations", "hours")
    op.drop_column("locations", "service_modes")
