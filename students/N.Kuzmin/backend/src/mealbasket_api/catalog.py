from collections.abc import Collection
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from mealbasket_core import Unit, calculate_nutrition, calculate_shopping
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .calculations import converted_quantity, planned_recipe
from .dependencies import CurrentUser, Db
from .models import Ingredient, MenuEntry, Recipe, RecipeIngredient, ShoppingPurchase
from .schemas import (
    Diet,
    IngredientInput,
    IngredientPriceInput,
    IngredientRead,
    Meal,
    Minutes,
    RecipeInput,
    RecipeLineRead,
    RecipeRead,
    RecipeSummary,
    RecordId,
    SearchTerm,
)

router = APIRouter(tags=["catalog"])
recipe_ingredients = selectinload(Recipe.ingredients).joinedload(
    RecipeIngredient.ingredient
)


def owned_ingredients(
    db: Session, owner_id: int, ids: Collection[int]
) -> dict[int, Ingredient]:
    ingredients = {
        ingredient.id: ingredient
        for ingredient in db.scalars(
            select(Ingredient).where(
                Ingredient.owner_id == owner_id, Ingredient.id.in_(ids)
            )
        )
    }
    if len(ingredients) != len(set(ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ингредиент не найден")
    return ingredients


def lock_ingredient(db: Session, owner_id: int, ingredient_id: int) -> Ingredient:
    # Serialize pantry corrections and purchases even if no stock row exists yet.
    ingredient = db.scalar(
        select(Ingredient)
        .where(Ingredient.owner_id == owner_id, Ingredient.id == ingredient_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if ingredient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ингредиент не найден")
    return ingredient


def owned_recipe(db: Session, owner_id: int, recipe_id: int) -> Recipe:
    recipe = db.scalar(
        select(Recipe)
        .options(recipe_ingredients)
        .where(Recipe.owner_id == owner_id, Recipe.id == recipe_id)
    )
    if recipe is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рецепт не найден")
    return recipe


def accepted_diets(diet: Diet) -> tuple[Diet, ...]:
    if diet == Diet.VEGAN:
        return (Diet.VEGAN,)
    if diet == Diet.VEGETARIAN:
        return (Diet.VEGETARIAN, Diet.VEGAN)
    return tuple(Diet)


def recipe_detail(recipe: Recipe) -> RecipeRead:
    summary = recipe_summary_read(recipe)
    return RecipeRead(
        **summary.model_dump(),
        instructions=recipe.instructions,
        ingredients=[
            RecipeLineRead(
                ingredient_id=line.ingredient_id,
                name=line.ingredient.name,
                quantity=line.quantity,
                unit=Unit(line.unit),
            )
            for line in recipe.ingredients
        ],
    )


def recipe_summary_read(recipe: Recipe) -> RecipeSummary:
    summary = RecipeSummary.model_validate(recipe)
    planned = planned_recipe(recipe, recipe.servings)
    nutrition = calculate_nutrition([planned])
    shopping = calculate_shopping([planned], {}, {})
    return summary.model_copy(
        update={
            "kcal_per_serving": nutrition.kcal / recipe.servings,
            "estimated_cost_per_serving": (
                shopping.estimated_total / recipe.servings
                if shopping.unpriced_items == 0
                else None
            ),
            "ingredient_ids": [line.ingredient_id for line in recipe.ingredients],
            "ingredient_quantities": {
                line.ingredient_id: converted_quantity(
                    line.quantity, Unit(line.unit), line.ingredient
                )
                for line in recipe.ingredients
            },
        }
    )


@router.get("/ingredients")
def list_ingredients(
    db: Db, user: CurrentUser, q: SearchTerm | None = None
) -> list[IngredientRead]:
    statement = select(Ingredient).where(Ingredient.owner_id == user.id)
    if q:
        statement = statement.where(Ingredient.name.icontains(q, autoescape=True))
    statement = statement.order_by(func.lower(Ingredient.name), Ingredient.id)
    return [
        IngredientRead.model_validate(ingredient)
        for ingredient in db.scalars(statement)
    ]


@router.post("/ingredients", status_code=status.HTTP_201_CREATED)
def create_ingredient(
    payload: IngredientInput, db: Db, user: CurrentUser
) -> IngredientRead:
    ingredient = Ingredient(
        **payload.model_dump(),
        owner_id=user.id,
        name_key=payload.name.casefold(),
    )
    db.add(ingredient)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == "uq_ingredients_owner_name":
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Ингредиент с таким названием уже есть"
            ) from error
        raise
    return IngredientRead.model_validate(ingredient)


@router.patch("/ingredients/{ingredient_id}")
def update_ingredient_price(
    ingredient_id: RecordId, payload: IngredientPriceInput, db: Db, user: CurrentUser
) -> IngredientRead:
    ingredient = db.scalar(
        update(Ingredient)
        .where(Ingredient.owner_id == user.id, Ingredient.id == ingredient_id)
        .values(**payload.model_dump(exclude_unset=True))
        .returning(Ingredient)
    )
    if ingredient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ингредиент не найден")
    db.commit()
    return IngredientRead.model_validate(ingredient)


@router.delete("/ingredients/{ingredient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ingredient(ingredient_id: RecordId, db: Db, user: CurrentUser) -> None:
    ingredient = lock_ingredient(db, user.id, ingredient_id)
    recipe_titles = db.scalars(
        select(Recipe.title)
        .join(RecipeIngredient, RecipeIngredient.recipe_id == Recipe.id)
        .where(
            Recipe.owner_id == user.id,
            RecipeIngredient.owner_id == user.id,
            RecipeIngredient.ingredient_id == ingredient_id,
        )
        .distinct()
        .order_by(Recipe.title)
    )
    used_in = list(recipe_titles)
    if used_in:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Ингредиент используется в рецептах: {', '.join(used_in)}. "
            "Удалите его из рецептов перед удалением из каталога.",
        )
    if (
        db.scalar(
            select(ShoppingPurchase.id)
            .where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
            .limit(1)
        )
        is not None
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ингредиент есть в истории покупок. Сначала снимите отметки о покупке.",
        )
    db.delete(ingredient)
    db.commit()


@router.get("/recipes")
def list_recipes(
    db: Db,
    user: CurrentUser,
    q: SearchTerm | None = None,
    meal: Meal | None = None,
    diet: Diet = Diet.ANY,
    max_minutes: Minutes | None = None,
    ingredient: RecordId | None = None,
    exclude: Annotated[list[RecordId] | None, Query(max_length=100)] = None,
) -> list[RecipeSummary]:
    statement = select(Recipe).where(Recipe.owner_id == user.id)
    statement = statement.options(recipe_ingredients)
    if q:
        statement = statement.where(
            or_(
                Recipe.title.icontains(q, autoescape=True),
                Recipe.description.icontains(q, autoescape=True),
                Recipe.ingredients.any(
                    RecipeIngredient.ingredient.has(
                        Ingredient.name.icontains(q, autoescape=True)
                    )
                ),
            )
        )
    if meal is not None:
        statement = statement.where(Recipe.meal == meal)
    if diet != Diet.ANY:
        statement = statement.where(Recipe.diet.in_(accepted_diets(diet)))
    if max_minutes is not None:
        statement = statement.where(Recipe.minutes <= max_minutes)
    if ingredient is not None:
        statement = statement.where(
            Recipe.ingredients.any(RecipeIngredient.ingredient_id == ingredient)
        )
    if exclude:
        statement = statement.where(
            ~Recipe.ingredients.any(RecipeIngredient.ingredient_id.in_(exclude))
        )
    statement = statement.order_by(func.lower(Recipe.title), Recipe.id)
    return [recipe_summary_read(recipe) for recipe in db.scalars(statement)]


@router.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: RecordId, db: Db, user: CurrentUser) -> RecipeRead:
    return recipe_detail(owned_recipe(db, user.id, recipe_id))


@router.post("/recipes", status_code=status.HTTP_201_CREATED)
def create_recipe(payload: RecipeInput, db: Db, user: CurrentUser) -> RecipeRead:
    ingredients = owned_ingredients(
        db, user.id, {line.ingredient_id for line in payload.ingredients}
    )
    for line in payload.ingredients:
        converted_quantity(line.quantity, line.unit, ingredients[line.ingredient_id])

    recipe = Recipe(
        **payload.model_dump(exclude={"ingredients"}),
        owner_id=user.id,
        ingredients=[
            RecipeIngredient(owner_id=user.id, position=position, **line.model_dump())
            for position, line in enumerate(payload.ingredients, start=1)
        ],
    )
    db.add(recipe)
    db.commit()
    return recipe_detail(owned_recipe(db, user.id, recipe.id))


@router.put("/recipes/{recipe_id}")
def update_recipe(
    recipe_id: RecordId, payload: RecipeInput, db: Db, user: CurrentUser
) -> RecipeRead:
    lock_editable_recipe(db, user.id, recipe_id)
    recipe = owned_recipe(db, user.id, recipe_id)
    ingredients = owned_ingredients(
        db, user.id, {line.ingredient_id for line in payload.ingredients}
    )
    for line in payload.ingredients:
        converted_quantity(line.quantity, line.unit, ingredients[line.ingredient_id])
    for field in (
        "title",
        "description",
        "meal",
        "diet",
        "minutes",
        "servings",
        "instructions",
    ):
        setattr(recipe, field, getattr(payload, field))
    recipe.ingredients.clear()
    db.flush()
    recipe.ingredients = [
        RecipeIngredient(owner_id=user.id, position=position, **line.model_dump())
        for position, line in enumerate(payload.ingredients, start=1)
    ]
    db.commit()
    return recipe_detail(owned_recipe(db, user.id, recipe.id))


@router.delete("/recipes/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipe(recipe_id: RecordId, db: Db, user: CurrentUser) -> None:
    lock_editable_recipe(db, user.id, recipe_id)
    recipe = owned_recipe(db, user.id, recipe_id)
    db.delete(recipe)
    db.commit()


def lock_editable_recipe(db: Session, owner_id: int, recipe_id: int) -> None:
    recipe = db.scalar(
        select(Recipe.id)
        .where(Recipe.owner_id == owner_id, Recipe.id == recipe_id)
        .with_for_update()
    )
    if recipe is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рецепт не найден")
    if (
        db.scalar(
            select(MenuEntry.id)
            .where(
                MenuEntry.owner_id == owner_id,
                MenuEntry.recipe_id == recipe_id,
                MenuEntry.consumed.is_not(None),
            )
            .limit(1)
        )
        is not None
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Сначала отмените отметку о приготовлении этого рецепта в меню.",
        )
