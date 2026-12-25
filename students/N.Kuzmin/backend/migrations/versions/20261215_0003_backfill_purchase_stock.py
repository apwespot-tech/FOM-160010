"""Transfer current-week purchases from before stock tracking into pantry."""

from alembic import op

revision = "20261215_0003"
down_revision = "20261215_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Older checked purchases have no tracked pantry quantity. Backfill only the
    # active week so old, already-consumed purchases are not added as new stock.
    op.execute(
        """
        INSERT INTO pantry_stock (owner_id, ingredient_id, quantity)
        SELECT owner_id, ingredient_id, SUM(quantity - stocked_quantity)
        FROM shopping_purchases
        WHERE week_start = date_trunc('week', CURRENT_DATE)::date
          AND quantity > stocked_quantity
        GROUP BY owner_id, ingredient_id
        ON CONFLICT (owner_id, ingredient_id)
        DO UPDATE SET quantity = pantry_stock.quantity + EXCLUDED.quantity
        """
    )
    op.execute(
        """
        UPDATE shopping_purchases
        SET stocked_quantity = quantity
        WHERE week_start = date_trunc('week', CURRENT_DATE)::date
          AND quantity > stocked_quantity
        """
    )


def downgrade() -> None:
    # The migrated stock can no longer be distinguished from manually added stock.
    # Keep pantry quantities intact when rolling back the tracking column.
    pass
