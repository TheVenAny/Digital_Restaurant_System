"""Add missing columns to orders table."""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20261116_01"
down_revision = "20261109_05"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "orders",
        sa.Column("source", sa.String(32), nullable=False, server_default="web"),
    )
    op.add_column(
        "orders",
        sa.Column("table_id", sa.String(128), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("confirmed_fulfillment_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("discount_minor", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "orders",
        sa.Column("fees_minor", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "orders",
        sa.Column("tip_minor", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "orders",
        sa.Column("estimate_minutes", sa.Integer(), nullable=True),
    )
    
    # Update order_items table
    op.add_column(
        "order_items",
        sa.Column("item_name", sa.String(255), nullable=True),
    )
    op.add_column(
        "order_items",
        sa.Column("item_price_minor", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("line_total_minor", sa.Integer(), nullable=False, server_default="0"),
    )
    
    # Update payments table - rename column
    op.add_column(
        "payments",
        sa.Column("provider_payment_reference", sa.String(256), nullable=True),
    )


def downgrade():
    op.drop_column("orders", "source")
    op.drop_column("orders", "table_id")
    op.drop_column("orders", "confirmed_fulfillment_at")
    op.drop_column("orders", "discount_minor")
    op.drop_column("orders", "fees_minor")
    op.drop_column("orders", "tip_minor")
    op.drop_column("orders", "estimate_minutes")
    op.drop_column("order_items", "item_name")
    op.drop_column("order_items", "item_price_minor")
    op.drop_column("order_items", "line_total_minor")
    op.drop_column("payments", "provider_payment_reference")
