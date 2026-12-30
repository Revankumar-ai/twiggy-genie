
"""add offers and order discounts

Revision ID: e5869ff0b4ec
Revises: 48865318e5c4
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5869ff0b4ec"
down_revision: Union[str, Sequence[str], None] = "78c9a4207294"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # Create offers table
    op.create_table(
        "offers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("offer_category", sa.String(length=30), nullable=False),
        sa.Column("target", sa.String(length=20), nullable=False),
        sa.Column("trigger_type", sa.String(length=20), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=True),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("discount_value", sa.Float(), nullable=False),
        sa.Column("max_discount", sa.Float(), nullable=True),
        sa.Column("min_order_value", sa.Float(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usage_limit", sa.Integer(), nullable=True),
        sa.Column("usage_count", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_offers_code"),
    )

    # Add offer details to order confirmations
    op.add_column(
        "order_confirmations",
        sa.Column("offer_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "order_confirmations",
        sa.Column("offer_code", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "order_confirmations",
        sa.Column("offer_target", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "order_confirmations",
        sa.Column(
            "offer_discount",
            sa.Float(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    op.create_foreign_key(
        "fk_order_confirmations_offer_id_offers",
        "order_confirmations",
        "offers",
        ["offer_id"],
        ["id"],
    )

    # Add offer details to orders
    op.add_column(
        "orders",
        sa.Column("offer_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("offer_code", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("offer_target", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column(
            "offer_discount",
            sa.Float(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    op.create_foreign_key(
        "fk_orders_offer_id_offers",
        "orders",
        "offers",
        ["offer_id"],
        ["id"],
    )


def downgrade() -> None:

    op.drop_constraint(
        "fk_orders_offer_id_offers",
        "orders",
        type_="foreignkey",
    )

    op.drop_column("orders", "offer_discount")
    op.drop_column("orders", "offer_target")
    op.drop_column("orders", "offer_code")
    op.drop_column("orders", "offer_id")

    op.drop_constraint(
        "fk_order_confirmations_offer_id_offers",
        "order_confirmations",
        type_="foreignkey",
    )

    op.drop_column("order_confirmations", "offer_discount")
    op.drop_column("order_confirmations", "offer_target")
    op.drop_column("order_confirmations", "offer_code")
    op.drop_column("order_confirmations", "offer_id")

    op.drop_table("offers")
