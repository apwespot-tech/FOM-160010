from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint(
            "household_size BETWEEN 1 AND 100", name="ck_users_household_size"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    household_size: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (Index("ix_auth_sessions_user", "user_id"),)

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship()


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_ingredients_owner_id"),
        UniqueConstraint("owner_id", "name_key", name="uq_ingredients_owner_name"),
        CheckConstraint("unit IN ('g', 'ml', 'pcs')", name="ck_ingredients_unit"),
        CheckConstraint("price >= 0", name="ck_ingredients_price"),
        CheckConstraint("price_quantity > 0", name="ck_ingredients_price_quantity"),
        CheckConstraint(
            "kcal >= 0 AND protein >= 0 AND fat >= 0 AND carbs >= 0",
            name="ck_ingredients_nutrition",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    name_key: Mapped[str] = mapped_column(String(360))
    unit: Mapped[str] = mapped_column(String(3))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    price_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    kcal: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    protein: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    fat: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    carbs: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_recipes_owner_id"),
        Index("ix_recipes_owner_filters", "owner_id", "meal", "minutes"),
        CheckConstraint(
            "meal IN ('breakfast', 'lunch', 'dinner')", name="ck_recipes_meal"
        ),
        CheckConstraint(
            "diet IN ('any', 'vegetarian', 'vegan')", name="ck_recipes_diet"
        ),
        CheckConstraint("minutes BETWEEN 1 AND 1440", name="ck_recipes_minutes"),
        CheckConstraint("servings BETWEEN 1 AND 100", name="ck_recipes_servings"),
        CheckConstraint(
            "cardinality(instructions) BETWEEN 1 AND 40", name="ck_recipes_instructions"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    meal: Mapped[str] = mapped_column(String(9))
    diet: Mapped[str] = mapped_column(String(10))
    minutes: Mapped[int]
    servings: Mapped[int]
    cover: Mapped[str | None] = mapped_column(String(64))
    instructions: Mapped[list[str]] = mapped_column(ARRAY(Text))
    ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="recipe",
        order_by="RecipeIngredient.position",
        cascade="all, delete-orphan",
    )


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "recipe_id"],
            ["recipes.owner_id", "recipes.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "recipe_id", "position", name="uq_recipe_ingredients_position"
        ),
        Index("ix_recipe_ingredients_owner_ingredient", "owner_id", "ingredient_id"),
        CheckConstraint("quantity > 0", name="ck_recipe_ingredients_quantity"),
        CheckConstraint(
            "unit IN ('g', 'kg', 'ml', 'l', 'pcs')", name="ck_recipe_ingredients_unit"
        ),
        CheckConstraint(
            "position BETWEEN 1 AND 60", name="ck_recipe_ingredients_position"
        ),
    )

    owner_id: Mapped[int]
    recipe_id: Mapped[int] = mapped_column(primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit: Mapped[str] = mapped_column(String(3))
    position: Mapped[int]
    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")
    ingredient: Mapped[Ingredient] = relationship(viewonly=True)


class MenuWeek(Base):
    __tablename__ = "menu_weeks"
    __table_args__ = (
        CheckConstraint(
            "EXTRACT(ISODOW FROM week_start) = 1", name="ck_menu_weeks_monday"
        ),
        CheckConstraint("budget >= 0", name="ck_menu_weeks_budget"),
        CheckConstraint(
            "diet IN ('any', 'vegetarian', 'vegan')", name="ck_menu_weeks_diet"
        ),
    )

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    diet: Mapped[str] = mapped_column(String(10), server_default="any")


class WeekExclusion(Base):
    __tablename__ = "week_exclusions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        Index("ix_week_exclusions_owner_ingredient", "owner_id", "ingredient_id"),
    )

    owner_id: Mapped[int] = mapped_column(primary_key=True)
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(primary_key=True)


class MenuEntry(Base):
    __tablename__ = "menu_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["owner_id", "recipe_id"],
            ["recipes.owner_id", "recipes.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "owner_id",
            "week_start",
            "menu_date",
            "meal",
            name="uq_menu_entries_week_slot",
        ),
        Index("ix_menu_entries_owner_recipe", "owner_id", "recipe_id"),
        CheckConstraint(
            "menu_date - week_start BETWEEN 0 AND 6", name="ck_menu_entries_date"
        ),
        CheckConstraint(
            "meal IN ('breakfast', 'lunch', 'dinner')", name="ck_menu_entries_meal"
        ),
        CheckConstraint("servings BETWEEN 1 AND 100", name="ck_menu_entries_servings"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int]
    week_start: Mapped[date] = mapped_column(Date)
    menu_date: Mapped[date] = mapped_column(Date)
    meal: Mapped[str] = mapped_column(String(9))
    recipe_id: Mapped[int]
    servings: Mapped[int]
    consumed: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True))
    recipe: Mapped[Recipe] = relationship(viewonly=True)


class PantryStock(Base):
    __tablename__ = "pantry_stock"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("quantity > 0", name="ck_pantry_stock_quantity"),
    )

    owner_id: Mapped[int] = mapped_column(primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    ingredient: Mapped[Ingredient] = relationship(viewonly=True)


class ShoppingPurchase(Base):
    __tablename__ = "shopping_purchases"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["owner_id", "ingredient_id"],
            ["ingredients.owner_id", "ingredients.id"],
            ondelete="CASCADE",
        ),
        Index("ix_shopping_purchases_owner_ingredient", "owner_id", "ingredient_id"),
        Index("ix_shopping_purchases_owner_week", "owner_id", "week_start"),
        CheckConstraint("quantity > 0", name="ck_shopping_purchases_quantity"),
        CheckConstraint("package_size > 0", name="ck_purchase_package_size"),
        CheckConstraint("package_price >= 0", name="ck_purchase_package_price"),
        CheckConstraint(
            "stocked_quantity BETWEEN 0 AND quantity", name="ck_purchase_stocked"
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    owner_id: Mapped[int]
    week_start: Mapped[date] = mapped_column(Date)
    ingredient_id: Mapped[int]
    package_size: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    package_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    quantity: Mapped[Decimal] = mapped_column(Numeric(22, 3))
    stocked_quantity: Mapped[Decimal] = mapped_column(
        Numeric(22, 3), server_default="0"
    )
    ingredient: Mapped[Ingredient] = relationship(viewonly=True)


class CustomShoppingItem(Base):
    __tablename__ = "custom_shopping_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        Index("ix_custom_shopping_items_week", "owner_id", "week_start"),
        CheckConstraint(
            "length(btrim(name)) > 0", name="ck_custom_shopping_items_name"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int]
    week_start: Mapped[date] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(120))
    checked: Mapped[bool] = mapped_column(server_default="false")
