"""Create location and location-specific menu tables.

Revision ID: 20261106_01
Revises: 20261104_01
Create Date: 2026-11-06
"""

import sqlalchemy as sa
from alembic import op

revision = "20261106_01"
down_revision = "20261104_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "locations",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("service_availability", sa.String(length=32), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("location_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "type IN ('restaurant', 'food_truck')",
            name="ck_locations_type",
        ),
        sa.CheckConstraint(
            "service_availability IN ('open', 'closed', 'paused', 'unavailable')",
            name="ck_locations_service_availability",
        ),
        sa.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_locations_coordinates_pair",
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_locations_latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_locations_longitude_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "menu_items",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=True),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("dietary_attributes", sa.JSON(), nullable=False),
        sa.Column("nutrition", sa.JSON(), nullable=True),
        sa.Column("allergen_information", sa.String(length=2000), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "price_minor >= 0",
            name="ck_menu_items_price_nonnegative",
        ),
        sa.CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="ck_menu_items_currency_format",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "menu_item_locations",
        sa.Column("location_id", sa.String(length=128), nullable=False),
        sa.Column("menu_item_id", sa.String(length=128), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.CheckConstraint(
            "(price_minor IS NULL AND currency IS NULL) OR "
            "(price_minor IS NOT NULL AND currency IS NOT NULL)",
            name="ck_menu_item_locations_price_override_pair",
        ),
        sa.CheckConstraint(
            "price_minor IS NULL OR price_minor >= 0",
            name="ck_menu_item_locations_price_nonnegative",
        ),
        sa.CheckConstraint(
            "currency IS NULL OR "
            "(length(currency) = 3 AND currency = upper(currency))",
            name="ck_menu_item_locations_currency_format",
        ),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("location_id", "menu_item_id"),
    )


def downgrade() -> None:
    op.drop_table("menu_item_locations")
    op.drop_table("menu_items")
    op.drop_table("locations")
