"""Add district search field to parking lots.

Revision ID: 20261002_07
Revises: 20261002_06
"""
from alembic import op
import sqlalchemy as sa

revision = "20261002_07"
down_revision = "20261002_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "district" not in columns:
        op.add_column("parking_lots", sa.Column("district", sa.String(length=50), nullable=True))
        op.create_index("ix_parking_lots_district", "parking_lots", ["district"], unique=False)


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("parking_lots")}
    if "district" in columns:
        op.drop_index("ix_parking_lots_district", table_name="parking_lots")
        op.drop_column("parking_lots", "district")
