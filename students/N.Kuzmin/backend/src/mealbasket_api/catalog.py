from collections.abc import Collection
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from mealbasket_core import Unit
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .calculations import converted_quantity
from .dependencies import CurrentUser, Db
from .models import Ingredient, Recipe, RecipeIngredient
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
    summary = RecipeSummary.model_validate(recipe)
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


@router.get("/recipes")
def list_recipes(
    db: Db,
    user: CurrentUser,
    q: SearchTerm | None = None,
    meal: Meal | None = None,
    diet: Diet = Diet.ANY,
    max_minutes: Minutes | None = None,
    exclude: Annotated[list[RecordId] | None, Query(max_length=100)] = None,
) -> list[RecipeSummary]:
    statement = select(Recipe).where(Recipe.owner_id == user.id)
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
    if exclude:
        statement = statement.where(
            ~Recipe.ingredients.any(RecipeIngredient.ingredient_id.in_(exclude))
        )
    statement = statement.order_by(func.lower(Recipe.title), Recipe.id)
    return [RecipeSummary.model_validate(recipe) for recipe in db.scalars(statement)]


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
