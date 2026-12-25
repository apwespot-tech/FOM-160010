"""Expand active-week legacy purchases to full package quantities."""

from alembic import op

revision = "20261215_0004"
down_revision = "20261215_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Earlier versions recorded only the required amount after a purchase was
    # checked. A checked item represents whole packages, so restore each active
    # purchase to the nearest full package quantity and add only the difference.
    op.execute(
        """
        WITH targets AS (
            SELECT
                purchase.owner_id,
                purchase.week_start,
                purchase.ingredient_id,
                GREATEST(
                    CEIL(purchase.quantity / ingredient.price_quantity)
                        * ingredient.price_quantity,
                    purchase.stocked_quantity
                ) AS target_quantity,
                purchase.stocked_quantity
            FROM shopping_purchases AS purchase
            JOIN ingredients AS ingredient
              ON ingredient.owner_id = purchase.owner_id
             AND ingredient.id = purchase.ingredient_id
            WHERE purchase.week_start = date_trunc('week', CURRENT_DATE)::date
        ), additions AS (
            SELECT owner_id, ingredient_id,
                   SUM(target_quantity - stocked_quantity) AS quantity
            FROM targets
            WHERE target_quantity > stocked_quantity
            GROUP BY owner_id, ingredient_id
        )
        INSERT INTO pantry_stock (owner_id, ingredient_id, quantity)
        SELECT owner_id, ingredient_id, quantity
        FROM additions
        ON CONFLICT (owner_id, ingredient_id)
        DO UPDATE SET quantity = pantry_stock.quantity + EXCLUDED.quantity
        """
    )
    op.execute(
        """
        UPDATE shopping_purchases AS purchase
        SET quantity = target.target_quantity,
            stocked_quantity = target.target_quantity
        FROM (
            SELECT
                purchase.owner_id,
                purchase.week_start,
                purchase.ingredient_id,
                GREATEST(
                    CEIL(purchase.quantity / ingredient.price_quantity)
                        * ingredient.price_quantity,
                    purchase.stocked_quantity
                ) AS target_quantity
            FROM shopping_purchases AS purchase
            JOIN ingredients AS ingredient
              ON ingredient.owner_id = purchase.owner_id
             AND ingredient.id = purchase.ingredient_id
            WHERE purchase.week_start = date_trunc('week', CURRENT_DATE)::date
        ) AS target
        WHERE purchase.owner_id = target.owner_id
          AND purchase.week_start = target.week_start
          AND purchase.ingredient_id = target.ingredient_id
        """
    )


def downgrade() -> None:
    # The added pantry quantities cannot be separated from later stock edits.
    # Keep user stock intact when rolling back this data migration.
    pass
