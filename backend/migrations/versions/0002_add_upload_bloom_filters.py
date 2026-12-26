"""Persist per-user upload Bloom filters.

Revision ID: 0002_upload_bloom_filters
Revises: 0001_create_cases
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_upload_bloom_filters"
down_revision = "0001_create_cases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "upload_bloom_filters",
        sa.Column("owner_id", sa.String(length=100), nullable=False),
        sa.Column("bits", sa.LargeBinary(), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("owner_id"),
    )
    op.alter_column("upload_bloom_filters", "item_count", server_default=None)


def downgrade() -> None:
    op.drop_table("upload_bloom_filters")
