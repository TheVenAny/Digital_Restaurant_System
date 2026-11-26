"""Create the dining tables, sessions, assignments and service requests.

Revision ID: 20261126_01
Revises: 20261123_01
"""

import sqlalchemy as sa
from alembic import op

revision = "20261126_01"
down_revision = "20261123_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dining_tables",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("location_id", sa.String(128), nullable=False),
        sa.Column("table_label", sa.String(64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(location_id)) > 0", name="ck_dining_tables_location_present"
        ),
        sa.CheckConstraint(
            "length(trim(table_label)) > 0", name="ck_dining_tables_label_present"
        ),
    )
    op.create_table(
        "table_sessions",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("table_id", sa.String(128), sa.ForeignKey("dining_tables.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("guest_count", sa.Integer()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('active','ended','cancelled')", name="ck_table_sessions_status"
        ),
        sa.CheckConstraint(
            "length(trim(table_id)) > 0", name="ck_table_sessions_table_present"
        ),
    )
    op.create_table(
        "table_assignments",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("table_id", sa.String(128), sa.ForeignKey("dining_tables.id"), nullable=False),
        sa.Column("staff_member_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('assigned','released')", name="ck_table_assignments_status"
        ),
        sa.CheckConstraint(
            "length(trim(staff_member_id)) > 0", name="ck_table_assignments_staff_present"
        ),
        sa.CheckConstraint(
            "length(trim(table_id)) > 0", name="ck_table_assignments_table_present"
        ),
    )
    op.create_table(
        "service_requests",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("table_id", sa.String(128), sa.ForeignKey("dining_tables.id"), nullable=False),
        sa.Column("request_type", sa.String(32), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("staff_member_id", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("handled_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(table_id)) > 0", name="ck_service_requests_table_present"
        ),
        sa.CheckConstraint(
            "request_type IN ('server','bill','other')", name="ck_service_requests_type"
        ),
        sa.CheckConstraint(
            "status IN ('open','claimed','handled','cancelled')",
            name="ck_service_requests_status",
        ),
        sa.CheckConstraint(
            "note IS NULL OR length(note) <= 500", name="ck_service_requests_note_length"
        ),
    )


def downgrade() -> None:
    op.drop_table("service_requests")
    op.drop_table("table_assignments")
    op.drop_table("table_sessions")
    op.drop_table("dining_tables")
