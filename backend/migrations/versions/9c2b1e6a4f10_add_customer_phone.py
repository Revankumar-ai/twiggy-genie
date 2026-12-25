"""Add customer phone number.

Revision ID: 9c2b1e6a4f10
Revises: 6d7ac88a3ea2
Create Date: 2026-12-25
"""
from alembic import op
import sqlalchemy as sa

revision = "9c2b1e6a4f10"
down_revision = "6d7ac88a3ea2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone", sa.String(length=20), nullable=True))
    op.create_index("ix_users_phone", "users", ["phone"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_users_phone", table_name="users")
    op.drop_column("users", "phone")
