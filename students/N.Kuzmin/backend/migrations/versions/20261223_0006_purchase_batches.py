"""Freeze package prices and sizes for every purchase batch."""

import sqlalchemy as sa
from alembic import op

revision = "20261223_0006"
down_revision = "20261215_0005"
branch_labels = None
depends_on = None

TABLE = "shopping_purchases"
PK = "shopping_purchases_pkey"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("id", sa.Integer, sa.Identity(), nullable=False))
    op.add_column(TABLE, sa.Column("package_size", sa.Numeric(12, 3)))
    op.add_column(TABLE, sa.Column("package_price", sa.Numeric(12, 2)))
    # Older records only carried quantities. The current catalog is the only
    # available estimate when migrating those rows.
    op.execute("""
        UPDATE shopping_purchases p
        SET package_size = i.price_quantity, package_price = i.price
        FROM ingredients i
        WHERE (i.owner_id, i.id) = (p.owner_id, p.ingredient_id)
    """)
    op.alter_column(TABLE, "package_size", nullable=False)
    op.create_check_constraint("ck_purchase_package_size", TABLE, "package_size > 0")
    op.create_check_constraint("ck_purchase_package_price", TABLE, "package_price >= 0")
    op.create_check_constraint(
        "ck_purchase_stocked", TABLE, "stocked_quantity BETWEEN 0 AND quantity"
    )
    op.create_index(
        "ix_shopping_purchases_owner_week", TABLE, ["owner_id", "week_start"]
    )
    op.drop_constraint(PK, TABLE, type_="primary")
    op.create_primary_key(PK, TABLE, ["id"])


def downgrade() -> None:
    # The earlier schema can only represent one combined amount per ingredient.
    op.execute("""
        WITH totals AS (
            SELECT min(id) AS first_id, sum(quantity) AS quantity,
                   sum(stocked_quantity) AS stocked
            FROM shopping_purchases GROUP BY owner_id, week_start, ingredient_id
        )
        UPDATE shopping_purchases p SET quantity = t.quantity, stocked_quantity = t.stocked
        FROM totals t WHERE p.id = t.first_id
    """)
    op.execute("""
        DELETE FROM shopping_purchases WHERE id NOT IN (
            SELECT min(id) FROM shopping_purchases GROUP BY owner_id, week_start, ingredient_id
        )
    """)
    op.drop_constraint(PK, TABLE, type_="primary")
    op.create_primary_key(PK, TABLE, ["owner_id", "week_start", "ingredient_id"])
    op.drop_index("ix_shopping_purchases_owner_week", table_name=TABLE)
    for constraint in (
        "ck_purchase_package_size",
        "ck_purchase_package_price",
        "ck_purchase_stocked",
    ):
        op.drop_constraint(constraint, TABLE, type_="check")
    for column in ("id", "package_price", "package_size"):
        op.drop_column(TABLE, column)
