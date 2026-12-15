from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from mealbasket_core import PlannedRecipe, calculate_nutrition
from sqlalchemy import case, delete, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from .calculations import planned_recipe
from .catalog import accepted_diets, owned_ingredients, owned_recipe
from .dependencies import CurrentUser, Db
from .models import MenuEntry, MenuWeek, Recipe, RecipeIngredient, WeekExclusion
from .schemas import (
    BatchInput,
    CalendarDate,
    Diet,
    EntryInput,
    EntryRead,
    Meal,
    NutritionRead,
    RecipeSummary,
    ViolationRead,
    WeekRead,
    WeekSettingsInput,
    WeekStart,
)

router = APIRouter(prefix="/weeks/{week_start}", tags=["menu"])


@dataclass(slots=True)
class LoadedWeek:
    budget: Decimal | None
    diet: Diet
    excluded_ingredient_ids: list[int]
    entries: list[MenuEntry]

    def planned_recipes(self) -> list[PlannedRecipe]:
        return [planned_recipe(entry.recipe, entry.servings) for entry in self.entries]


def load_week(db: Session, owner_id: int, week_start: date) -> LoadedWeek:
    week = db.scalar(
        select(MenuWeek)
        .where(MenuWeek.owner_id == owner_id, MenuWeek.week_start == week_start)
        .with_for_update(read=True)
    )
    if week is None:
        return LoadedWeek(None, Diet.ANY, [], [])

    meal_order = case(
        {Meal.BREAKFAST: 0, Meal.LUNCH: 1, Meal.DINNER: 2}, value=MenuEntry.meal
    )
    entries = db.scalars(
        select(MenuEntry)
        .options(
            joinedload(MenuEntry.recipe)
            .selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
        )
        .where(MenuEntry.owner_id == owner_id, MenuEntry.week_start == week_start)
        .order_by(MenuEntry.menu_date, meal_order)
        .execution_options(populate_existing=True)
    )
    excluded_ids = db.scalars(
        select(WeekExclusion.ingredient_id)
        .where(
            WeekExclusion.owner_id == owner_id, WeekExclusion.week_start == week_start
        )
        .order_by(WeekExclusion.ingredient_id)
    )
    return LoadedWeek(week.budget, Diet(week.diet), list(excluded_ids), list(entries))


def lock_week(db: Session, owner_id: int, week_start: date) -> MenuWeek:
    # All mutations of the same week acquire this lock before inspecting or writing entries.
    db.execute(
        insert(MenuWeek)
        .values(owner_id=owner_id, week_start=week_start)
        .on_conflict_do_nothing(index_elements=[MenuWeek.owner_id, MenuWeek.week_start])
    )
    return db.scalars(
        select(MenuWeek)
        .where(MenuWeek.owner_id == owner_id, MenuWeek.week_start == week_start)
        .with_for_update()
    ).one()


def validate_slot(week_start: date, menu_date: date) -> None:
    if not 0 <= (menu_date - week_start).days <= 6:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Дата приёма пищи должна входить в выбранную неделю",
        )


def week_read(week: LoadedWeek, week_start: date) -> WeekRead:
    entries: list[EntryRead] = []
    violations: list[ViolationRead] = []
    exclusions = set(week.excluded_ingredient_ids)
    diets = accepted_diets(week.diet)
    for entry in week.entries:
        entries.append(
            EntryRead(
                id=entry.id,
                date=entry.menu_date,
                meal=Meal(entry.meal),
                recipe=RecipeSummary.model_validate(entry.recipe),
                servings=entry.servings,
            )
        )
        if entry.recipe.diet not in diets:
            violations.append(ViolationRead(entry_id=entry.id, reason="diet"))
        if any(line.ingredient_id in exclusions for line in entry.recipe.ingredients):
            violations.append(ViolationRead(entry_id=entry.id, reason="ingredient"))
    return WeekRead(
        week_start=week_start,
        budget=week.budget,
        diet=week.diet,
        excluded_ingredient_ids=week.excluded_ingredient_ids,
        entries=entries,
        nutrition=NutritionRead.model_validate(
            calculate_nutrition(week.planned_recipes())
        ),
        violations=violations,
    )


def save_week(db: Session, owner_id: int, week_start: date) -> WeekRead:
    db.flush()
    response = week_read(load_week(db, owner_id, week_start), week_start)
    db.commit()
    return response


@router.get("")
def get_week(week_start: WeekStart, db: Db, user: CurrentUser) -> WeekRead:
    return week_read(load_week(db, user.id, week_start), week_start)


@router.put("/settings")
def update_settings(
    week_start: WeekStart, payload: WeekSettingsInput, db: Db, user: CurrentUser
) -> WeekRead:
    if payload.excluded_ingredient_ids:
        owned_ingredients(db, user.id, payload.excluded_ingredient_ids)
    week = lock_week(db, user.id, week_start)
    week.budget = payload.budget
    week.diet = payload.diet
    db.execute(
        delete(WeekExclusion).where(
            WeekExclusion.owner_id == user.id, WeekExclusion.week_start == week_start
        )
    )
    db.add_all(
        WeekExclusion(
            owner_id=user.id, week_start=week_start, ingredient_id=ingredient_id
        )
        for ingredient_id in payload.excluded_ingredient_ids
    )
    return save_week(db, user.id, week_start)


@router.put("/entries/{menu_date}/{meal}")
def put_entry(
    week_start: WeekStart,
    menu_date: CalendarDate,
    meal: Meal,
    payload: EntryInput,
    db: Db,
    user: CurrentUser,
) -> WeekRead:
    validate_slot(week_start, menu_date)
    owned_recipe(db, user.id, payload.recipe_id)
    lock_week(db, user.id, week_start)
    db.execute(
        insert(MenuEntry)
        .values(
            owner_id=user.id,
            week_start=week_start,
            menu_date=menu_date,
            meal=meal,
            recipe_id=payload.recipe_id,
            servings=payload.servings,
        )
        .on_conflict_do_update(
            constraint="uq_menu_entries_week_slot",
            set_={"recipe_id": payload.recipe_id, "servings": payload.servings},
        )
    )
    return save_week(db, user.id, week_start)


@router.delete("/entries/{menu_date}/{meal}")
def delete_entry(
    week_start: WeekStart,
    menu_date: CalendarDate,
    meal: Meal,
    db: Db,
    user: CurrentUser,
) -> WeekRead:
    validate_slot(week_start, menu_date)
    lock_week(db, user.id, week_start)
    db.execute(
        delete(MenuEntry).where(
            MenuEntry.owner_id == user.id,
            MenuEntry.week_start == week_start,
            MenuEntry.menu_date == menu_date,
            MenuEntry.meal == meal,
        )
    )
    return save_week(db, user.id, week_start)


@router.post("/entries/batch")
def add_entries(
    week_start: WeekStart, payload: BatchInput, db: Db, user: CurrentUser
) -> WeekRead:
    for entry in payload.entries:
        validate_slot(week_start, entry.date)
    recipe_ids = {entry.recipe_id for entry in payload.entries}
    owned_ids = set(
        db.scalars(
            select(Recipe.id).where(
                Recipe.owner_id == user.id, Recipe.id.in_(recipe_ids)
            )
        )
    )
    if owned_ids != recipe_ids:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рецепт не найден")

    lock_week(db, user.id, week_start)
    slots = [(entry.date, entry.meal) for entry in payload.entries]
    if (
        db.scalar(
            select(MenuEntry.id)
            .where(
                MenuEntry.owner_id == user.id,
                MenuEntry.week_start == week_start,
                tuple_(MenuEntry.menu_date, MenuEntry.meal).in_(slots),
            )
            .limit(1)
        )
        is not None
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Один из приёмов пищи уже занят")

    db.add_all(
        MenuEntry(
            owner_id=user.id,
            week_start=week_start,
            menu_date=entry.date,
            meal=entry.meal,
            recipe_id=entry.recipe_id,
            servings=entry.servings,
        )
        for entry in payload.entries
    )
    return save_week(db, user.id, week_start)
