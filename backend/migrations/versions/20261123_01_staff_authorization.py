"""Create staff authorization tables.

Revision ID: 20261123_01
Revises: 20261118_03
"""

import sqlalchemy as sa
from alembic import op

revision = "20261123_01"
down_revision = "20261118_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "permissions",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_permissions_name_present"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_permissions_name"),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_roles_name_present"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )
    op.create_table(
        "staff_accounts",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("login_identifier", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=True),
        sa.Column("credential_reference", sa.String(length=256), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(login_identifier)) > 0",
            name="ck_staff_accounts_login_identifier_present",
        ),
        sa.CheckConstraint(
            "status IN ('active','inactive','suspended')",
            name="ck_staff_accounts_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("login_identifier"),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.String(length=128), nullable=False),
        sa.Column("permission_id", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )
    op.create_table(
        "staff_locations",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("staff_account_id", sa.String(length=128), nullable=False),
        sa.Column("location_id", sa.String(length=128), nullable=False),
        sa.Column("role_id", sa.String(length=128), nullable=False),
        sa.Column("grantor_id", sa.String(length=128), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(location_id)) > 0", name="ck_staff_locations_location_present"
        ),
        sa.ForeignKeyConstraint(["grantor_id"], ["staff_accounts.id"]),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"]),
        sa.ForeignKeyConstraint(["staff_account_id"], ["staff_accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "staff_account_id",
            "location_id",
            name="uq_staff_locations_account_location",
        ),
    )


def downgrade() -> None:
    op.drop_table("staff_locations")
    op.drop_table("role_permissions")
    op.drop_table("staff_accounts")
    op.drop_table("roles")
    op.drop_table("permissions")
