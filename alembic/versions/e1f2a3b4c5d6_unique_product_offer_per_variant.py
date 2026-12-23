"""one row per offer: unique on store + url + model + variant

A store can list several models or variants on one URL (GadgetByte rowspan
rows, or rows without their own link). The old unique constraint on
store + product_url made those overwrite each other.

Revision ID: e1f2a3b4c5d6
Revises: a3c04a0d0da3
Create Date: 2026-12-23 12:00:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, Sequence[str], None] = "a3c04a0d0da3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE products "
        "DROP CONSTRAINT IF EXISTS unique_store_product_url;"
    )

    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS unique_product_offer "
        "ON products (store, product_url, model_name, coalesce(variant, ''));"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS unique_product_offer;")

    # Keep only the most recently updated row per store + product_url so the
    # old constraint can be restored.
    op.execute(
        "DELETE FROM products p USING products q "
        "WHERE p.store = q.store AND p.product_url = q.product_url "
        "AND (p.updated_at, p.id::text) < (q.updated_at, q.id::text);"
    )

    op.execute(
        "ALTER TABLE products ADD CONSTRAINT unique_store_product_url "
        "UNIQUE (store, product_url);"
    )
