"""Create user catalogs, weekly menus, pantry stock and purchases."""

import sqlalchemy as sa
from alembic import op

revision = "20261215_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("token_digest", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_sessions_user", "auth_sessions", ["user_id"])
    op.create_table(
        "ingredients",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "owner_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("name_key", sa.String(360), nullable=False),
        sa.Column("unit", sa.String(3), nullable=False),
        sa.Column("price", sa.Numeric(12, 2)),
        sa.Column("price_quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("kcal", sa.Numeric(10, 3)),
        sa.Column("protein", sa.Numeric(10, 3)),
        sa.Column("fat", sa.Numeric(10, 3)),
        sa.Column("carbs", sa.Numeric(10, 3)),
        sa.UniqueConstraint("owner_id", "id", name="uq_ingredients_owner_id"),
        sa.UniqueConstraint("owner_id", "name_key", name="uq_ingredients_owner_name"),
        sa.CheckConstraint("unit IN ('g', 'ml', 'pcs')", name="ck_ingredients_unit"),
        sa.CheckConstraint("price >= 0", name="ck_ingredients_price"),
        sa.CheckConstraint("price_quantity > 0", name="ck_ingredients_price_quantity"),
        sa.CheckConstraint(
            "kcal >= 0 AND protein >= 0 AND fat >= 0 AND carbs >= 0",
            name="ck_ingredients_nutrition",
        ),
    )
    op.create_table(
        "recipes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "owner_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("meal", sa.String(9), nullable=False),
        sa.Column("diet", sa.String(10), nullable=False),
        sa.Column("minutes", sa.Integer, nullable=False),
        sa.Column("servings", sa.Integer, nullable=False),
        sa.Column("cover", sa.String(64)),
        sa.Column("instructions", sa.ARRAY(sa.Text), nullable=False),
        sa.UniqueConstraint("owner_id", "id", name="uq_recipes_owner_id"),
        sa.CheckConstraint(
            "meal IN ('breakfast', 'lunch', 'dinner')", name="ck_recipes_meal"
        ),
        sa.CheckConstraint(
            "diet IN ('any', 'vegetarian', 'vegan')", name="ck_recipes_diet"
        ),
        sa.CheckConstraint("minutes BETWEEN 1 AND 1440", name="ck_recipes_minutes"),
        sa.CheckConstraint("servings BETWEEN 1 AND 100", name="ck_recipes_servings"),
        sa.CheckConstraint(
            "cardinality(instructions) BETWEEN 1 AND 40", name="ck_recipes_instructions"
        ),
    )
    op.create_index(
        "ix_recipes_owner_filters", "recipes", ["owner_id", "meal", "minutes"]
    )
    op.create_table(
        "recipe_ingredients",
        sa.Column("owner_id", sa.Integer, nullable=False),
        sa.Column("recipe_id", sa.Integer, primary_key=True),
        sa.Column("ingredient_id", sa.Integer, primary_key=True),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit", sa.String(3), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "recipe_id"],
            ["recipes.owner_id", "recipes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "recipe_id", "position", name="uq_recipe_ingredients_position"
        ),
        sa.CheckConstraint("quantity > 0", name="ck_recipe_ingredients_quantity"),
        sa.CheckConstraint(
            "unit IN ('g', 'kg', 'ml', 'l', 'pcs')", name="ck_recipe_ingredients_unit"
        ),
        sa.CheckConstraint(
            "position BETWEEN 1 AND 60", name="ck_recipe_ingredients_position"
        ),
    )
    op.create_index(
        "ix_recipe_ingredients_owner_ingredient",
        "recipe_ingredients",
        ["owner_id", "ingredient_id"],
    )
    op.create_table(
        "menu_weeks",
        sa.Column(
            "owner_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("week_start", sa.Date, primary_key=True),
        sa.Column("budget", sa.Numeric(12, 2)),
        sa.Column("diet", sa.String(10), nullable=False, server_default="any"),
        sa.CheckConstraint(
            "EXTRACT(ISODOW FROM week_start) = 1", name="ck_menu_weeks_monday"
        ),
        sa.CheckConstraint("budget >= 0", name="ck_menu_weeks_budget"),
        sa.CheckConstraint(
            "diet IN ('any', 'vegetarian', 'vegan')", name="ck_menu_weeks_diet"
        ),
    )
    op.create_table(
        "week_exclusions",
        sa.Column("owner_id", sa.Integer, primary_key=True),
        sa.Column("week_start", sa.Date, primary_key=True),
        sa.Column("ingredient_id", sa.Integer, primary_key=True),
        sa.ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_week_exclusions_owner_ingredient",
        "week_exclusions",
        ["owner_id", "ingredient_id"],
    )
    op.create_table(
        "menu_entries",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, nullable=False),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("menu_date", sa.Date, nullable=False),
        sa.Column("meal", sa.String(9), nullable=False),
        sa.Column("recipe_id", sa.Integer, nullable=False),
        sa.Column("servings", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "recipe_id"],
            ["recipes.owner_id", "recipes.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "owner_id",
            "week_start",
            "menu_date",
            "meal",
            name="uq_menu_entries_week_slot",
        ),
        sa.CheckConstraint(
            "menu_date - week_start BETWEEN 0 AND 6", name="ck_menu_entries_date"
        ),
        sa.CheckConstraint(
            "meal IN ('breakfast', 'lunch', 'dinner')", name="ck_menu_entries_meal"
        ),
        sa.CheckConstraint(
            "servings BETWEEN 1 AND 100", name="ck_menu_entries_servings"
        ),
    )
    op.create_index(
        "ix_menu_entries_owner_recipe", "menu_entries", ["owner_id", "recipe_id"]
    )
    op.create_table(
        "pantry_stock",
        sa.Column("owner_id", sa.Integer, primary_key=True),
        sa.Column("ingredient_id", sa.Integer, primary_key=True),
        sa.Column("quantity", sa.Numeric(18, 3), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_pantry_stock_quantity"),
    )
    op.create_table(
        "shopping_purchases",
        sa.Column("owner_id", sa.Integer, primary_key=True),
        sa.Column("week_start", sa.Date, primary_key=True),
        sa.Column("ingredient_id", sa.Integer, primary_key=True),
        sa.Column("quantity", sa.Numeric(22, 3), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_shopping_purchases_quantity"),
    )
    op.create_index(
        "ix_shopping_purchases_owner_ingredient",
        "shopping_purchases",
        ["owner_id", "ingredient_id"],
    )


def downgrade() -> None:
    op.drop_table("shopping_purchases")
    op.drop_table("pantry_stock")
    op.drop_table("menu_entries")
    op.drop_table("week_exclusions")
    op.drop_table("menu_weeks")
    op.drop_table("recipe_ingredients")
    op.drop_table("recipes")
    op.drop_table("ingredients")
    op.drop_table("auth_sessions")
    op.drop_table("users")
