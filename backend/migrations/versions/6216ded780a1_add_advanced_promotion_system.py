"""add advanced promotion system

Revision ID: 6216ded780a1
Revises: e5869ff0b4ec
Create Date: 2026-12-30 16:05:05.964995

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6216ded780a1'
down_revision: Union[str, Sequence[str], None] = 'e5869ff0b4ec'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        "offer_redemptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("offer_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("discount_amount", sa.Integer(), nullable=False),
        sa.Column("platform_contribution", sa.Integer(), nullable=False),
        sa.Column("restaurant_contribution", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["offer_id"], ["offers.id"]),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "offer_id",
            "order_id",
            name="uq_offer_redemption_order",
        ),
    )

    op.create_index(
        "ix_offer_redemptions_offer_id",
        "offer_redemptions",
        ["offer_id"],
    )
    op.create_index(
        "ix_offer_redemptions_order_id",
        "offer_redemptions",
        ["order_id"],
    )
    op.create_index(
        "ix_offer_redemptions_status",
        "offer_redemptions",
        ["status"],
    )
    op.create_index(
        "ix_offer_redemptions_user_id",
        "offer_redemptions",
        ["user_id"],
    )

    # Add columns to existing offers with safe database defaults.
    op.add_column(
        "offers",
        sa.Column(
            "eligibility_type",
            sa.String(30),
            nullable=False,
            server_default="ALL_CUSTOMERS",
        ),
    )
    op.add_column(
        "offers",
        sa.Column("per_user_limit", sa.Integer(), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column("restaurant_id", sa.String(12), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column(
            "offer_type",
            sa.String(20),
            nullable=False,
            server_default="DISCOUNT",
        ),
    )
    op.add_column(
        "offers",
        sa.Column("buy_quantity", sa.Integer(), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column("free_quantity", sa.Integer(), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column(
            "platform_funding_percent",
            sa.Float(),
            nullable=False,
            server_default="100",
        ),
    )
    op.add_column(
        "offers",
        sa.Column(
            "restaurant_funding_percent",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "offers",
        sa.Column(
            "restaurant_participation_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "offers",
        sa.Column(
            "allow_platform_only",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "offers",
        sa.Column("platform_budget", sa.Integer(), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column(
            "platform_spent",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "offers",
        sa.Column(
            "platform_reserved",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    op.create_index(
        "ix_offers_restaurant_id",
        "offers",
        ["restaurant_id"],
    )

    op.create_foreign_key(
        "fk_offers_restaurant_id_restaurants",
        "offers",
        "restaurants",
        ["restaurant_id"],
        ["id"],
    )

    # Add funding fields to existing confirmations.
    op.add_column(
        "order_confirmations",
        sa.Column(
            "platform_discount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "order_confirmations",
        sa.Column(
            "restaurant_discount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )

    # Add funding fields to existing orders.
    op.add_column(
        "orders",
        sa.Column(
            "platform_discount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "restaurant_discount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )



def downgrade() -> None:
    """Downgrade schema."""

    op.drop_column("orders", "restaurant_discount")
    op.drop_column("orders", "platform_discount")

    op.drop_column("order_confirmations", "restaurant_discount")
    op.drop_column("order_confirmations", "platform_discount")

    op.drop_constraint(
        "fk_offers_restaurant_id_restaurants",
        "offers",
        type_="foreignkey",
    )

    op.drop_index("ix_offers_restaurant_id", table_name="offers")

    op.drop_column("offers", "platform_reserved")
    op.drop_column("offers", "platform_spent")
    op.drop_column("offers", "platform_budget")
    op.drop_column("offers", "allow_platform_only")
    op.drop_column("offers", "restaurant_participation_required")
    op.drop_column("offers", "restaurant_funding_percent")
    op.drop_column("offers", "platform_funding_percent")
    op.drop_column("offers", "free_quantity")
    op.drop_column("offers", "buy_quantity")
    op.drop_column("offers", "offer_type")
    op.drop_column("offers", "restaurant_id")
    op.drop_column("offers", "per_user_limit")
    op.drop_column("offers", "eligibility_type")

    op.drop_index(
        "ix_offer_redemptions_user_id",
        table_name="offer_redemptions",
    )
    op.drop_index(
        "ix_offer_redemptions_status",
        table_name="offer_redemptions",
    )
    op.drop_index(
        "ix_offer_redemptions_order_id",
        table_name="offer_redemptions",
    )
    op.drop_index(
        "ix_offer_redemptions_offer_id",
        table_name="offer_redemptions",
    )

    op.drop_table("offer_redemptions")
