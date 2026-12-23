from decimal import Decimal

from fastapi import HTTPException, status
from mealbasket_core import (
    IncompatibleUnitError,
    IngredientSpec,
    PlannedRecipe,
    RecipeLine,
    Unit,
    convert_quantity,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Ingredient, PantryStock, Recipe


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
