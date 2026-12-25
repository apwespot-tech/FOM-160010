from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from mealbasket_core import (
    IncompatibleUnitError,
    IngredientSpec,
    PlannedRecipe,
    PurchaseSummary,
    RecipeLine,
    Unit,
    convert_quantity,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Ingredient, PantryStock, Recipe, ShoppingPurchase


def converted_quantity(
    quantity: Decimal, unit: Unit, ingredient: Ingredient
) -> Decimal:
    try:
        return convert_quantity(quantity, unit, Unit(ingredient.unit))
    except IncompatibleUnitError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Единица {unit.value} несовместима с единицей {ingredient.unit} ({ingredient.name})",
        ) from error


def pantry_quantities(db: Session, owner_id: int) -> dict[int, Decimal]:
    return {
        ingredient_id: quantity
        for ingredient_id, quantity in db.execute(
            select(PantryStock.ingredient_id, PantryStock.quantity).where(
                PantryStock.owner_id == owner_id
            )
        )
    }


def ingredient_spec(ingredient: Ingredient) -> IngredientSpec:
    return IngredientSpec(
        id=ingredient.id,
        name=ingredient.name,
        unit=Unit(ingredient.unit),
        price=ingredient.price,
        price_quantity=ingredient.price_quantity,
        kcal=ingredient.kcal,
        protein=ingredient.protein,
        fat=ingredient.fat,
        carbs=ingredient.carbs,
    )


def planned_recipe(recipe: Recipe, servings: int) -> PlannedRecipe:
    return PlannedRecipe(
        servings=servings,
        base_servings=recipe.servings,
        title=recipe.title,
        ingredients=[
            RecipeLine(
                ingredient=ingredient_spec(line.ingredient),
                quantity=line.quantity,
                unit=Unit(line.unit),
            )
            for line in recipe.ingredients
        ],
    )


def shopping_inputs(
    db: Session, owner_id: int, week_start: date, consumed: dict[int, Decimal]
) -> tuple[dict[int, Decimal], dict[int, PurchaseSummary]]:
    """Use the same stock, consumption and paid amounts for preview and checkout."""
    pantry = pantry_quantities(db, owner_id)
    # Cooked meals are still in the plan. Credit precisely what they used.
    for key, amount in consumed.items():
        pantry[key] = pantry.get(key, Decimal(0)) + amount

    batch = ShoppingPurchase
    count = func.ceil(batch.quantity / batch.package_size)
    rows = db.execute(
        select(
            Ingredient,
            func.sum(batch.quantity),
            func.sum(batch.stocked_quantity),
            func.sum(count),
            func.sum(count * batch.package_price),
            func.bool_or(batch.package_price.is_(None)),
        )
        .join(
            batch,
            (batch.ingredient_id == Ingredient.id)
            & (batch.owner_id == Ingredient.owner_id),
        )
        .where(batch.owner_id == owner_id, batch.week_start == week_start)
        .group_by(Ingredient.id)
    )
    purchases: dict[int, PurchaseSummary] = {}
    for ingredient, quantity, transferred, packages, paid, unpriced in rows:
        key = ingredient.id
        # A stock correction can leave less on hand than was paid for.
        stock = pantry.get(key, Decimal(0))
        available = min(stock, transferred)
        pantry[key] = stock - available
        purchases[key] = PurchaseSummary(
            ingredient_spec(ingredient),
            quantity,
            available,
            int(packages),
            paid,
            unpriced,
        )
    return pantry, purchases
