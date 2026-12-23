"""baseline: create the original products table

The table used to be created by Base.metadata.create_all() at app startup,
so the first migration assumed it already existed. This baseline lets
`alembic upgrade head` build a fresh database. It does nothing on a
database that already has the table.

Revision ID: 0b5e1a2c3d4f
Revises:
Create Date: 2026-12-23 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0b5e1a2c3d4f"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("products"):
        return

    # The shape before d8f91141732f (naive timestamps, model_name VARCHAR,
    # no image_url / discounted_price); later migrations bring it up to date.
    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("store", sa.String(100), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("brand", sa.String(100), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("variant", sa.String(100), nullable=True),
        sa.Column("ram", sa.String(100), nullable=True),
        sa.Column("storage", sa.String(100), nullable=True),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("price_text", sa.String(100), nullable=True),
        sa.Column("price_type", sa.String(50), nullable=True),
        sa.Column("currency", sa.String(10), nullable=False),
        sa.Column("product_url", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("in_stock", sa.Boolean(), nullable=False),
        sa.Column("scraped_at", postgresql.TIMESTAMP(), nullable=True),
        sa.Column("created_at", postgresql.TIMESTAMP(), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(), nullable=False),
        sa.UniqueConstraint("store", "product_url", name="unique_store_product_url"),
    )


def downgrade() -> None:
    op.drop_table("products")
