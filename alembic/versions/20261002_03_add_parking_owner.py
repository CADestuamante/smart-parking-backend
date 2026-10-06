"""Add parking lot ownership for manager operations.

Revision ID: 20261002_03
Revises: 20260930_02
"""
from alembic import op
import sqlalchemy as sa

revision = "20261002_03"
down_revision = "20260930_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "owner_id" not in columns:
        op.add_column("parking_lots", sa.Column("owner_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            "fk_parking_lots_owner_id_users",
            "parking_lots",
            "users",
            ["owner_id"],
            ["id"],
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "owner_id" in columns:
        op.drop_constraint("fk_parking_lots_owner_id_users", "parking_lots", type_="foreignkey")
        op.drop_column("parking_lots", "owner_id")
