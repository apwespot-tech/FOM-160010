from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from mealbasket_core import (
    PlannedRecipe,
    calculate_nutrition,
    calculate_shopping,
    cooking_quantities,
)
from sqlalchemy import case, delete, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from .calculations import planned_recipe, shopping_inputs
from .catalog import accepted_diets, owned_ingredients, owned_recipe
from .dependencies import CurrentUser, Db
from .models import (
    MenuEntry,
    MenuWeek,
    PantryStock,
    Recipe,
    RecipeIngredient,
    WeekExclusion,
)
from .schemas import (
    BatchInput,
    CalendarDate,
    CookedInput,
    Diet,
    EntryInput,
    EntryRead,
    Meal,
    MoveEntryInput,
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

    def consumed_quantities(self) -> dict[int, Decimal]:
        totals: dict[int, Decimal] = {}
        for entry in self.entries:
            for key, value in (entry.consumed or {}).items():
                ingredient_id = int(key)
                totals[ingredient_id] = totals.get(ingredient_id, Decimal(0)) + Decimal(
                    value
                )
        return totals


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


def require_uncooked(
    db: Session, owner_id: int, week_start: date, menu_date: date, meal: Meal
) -> None:
    if (
        db.scalar(
            select(MenuEntry.id).where(
                MenuEntry.owner_id == owner_id,
                MenuEntry.week_start == week_start,
                MenuEntry.menu_date == menu_date,
                MenuEntry.meal == meal,
                MenuEntry.consumed.is_not(None),
            )
        )
        is not None
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Сначала отмените отметку о приготовлении блюда."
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
                cooked=entry.consumed is not None,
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
        daily_nutrition={
            week_start + timedelta(days=offset): NutritionRead.model_validate(
                calculate_nutrition(
                    [
                        planned_recipe(entry.recipe, entry.servings)
                        for entry in week.entries
                        if entry.menu_date == week_start + timedelta(days=offset)
                    ]
                )
            )
            for offset in range(7)
        },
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
    if payload.household_size is not None:
        user.household_size = payload.household_size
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
    require_uncooked(db, user.id, week_start, menu_date, meal)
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
    require_uncooked(db, user.id, week_start, menu_date, meal)
    db.execute(
        delete(MenuEntry).where(
            MenuEntry.owner_id == user.id,
            MenuEntry.week_start == week_start,
            MenuEntry.menu_date == menu_date,
            MenuEntry.meal == meal,
        )
    )
    return save_week(db, user.id, week_start)


@router.post("/entries/{menu_date}/{meal}/move")
def move_entry(
    week_start: WeekStart,
    menu_date: CalendarDate,
    meal: Meal,
    payload: MoveEntryInput,
    db: Db,
    user: CurrentUser,
) -> WeekRead:
    validate_slot(week_start, menu_date)
    validate_slot(week_start, payload.target_date)
    lock_week(db, user.id, week_start)
    require_uncooked(db, user.id, week_start, menu_date, meal)
    entry = db.scalar(
        select(MenuEntry)
        .where(
            MenuEntry.owner_id == user.id,
            MenuEntry.week_start == week_start,
            MenuEntry.menu_date == menu_date,
            MenuEntry.meal == meal,
        )
        .with_for_update()
    )
    if entry is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Блюдо в исходном слоте не найдено"
        )
    if (menu_date, meal) == (payload.target_date, payload.target_meal):
        return save_week(db, user.id, week_start)
    target_exists = db.scalar(
        select(MenuEntry.id).where(
            MenuEntry.owner_id == user.id,
            MenuEntry.week_start == week_start,
            MenuEntry.menu_date == payload.target_date,
            MenuEntry.meal == payload.target_meal,
        )
    )
    if target_exists is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "В целевом слоте уже есть блюдо")
    entry.menu_date = payload.target_date
    entry.meal = payload.target_meal
    return save_week(db, user.id, week_start)


@router.put("/entries/{menu_date}/{meal}/cooked")
def set_cooked(
    week_start: WeekStart,
    menu_date: CalendarDate,
    meal: Meal,
    payload: CookedInput,
    db: Db,
    user: CurrentUser,
) -> WeekRead:
    validate_slot(week_start, menu_date)
    lock_week(db, user.id, week_start)
    entry = db.scalar(
        select(MenuEntry)
        .where(
            MenuEntry.owner_id == user.id,
            MenuEntry.week_start == week_start,
            MenuEntry.menu_date == menu_date,
            MenuEntry.meal == meal,
        )
        .with_for_update()
    )
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Блюдо не найдено")
    if payload.cooked == (entry.consumed is not None):
        return save_week(db, user.id, week_start)

    db.scalar(select(Recipe.id).where(Recipe.id == entry.recipe_id).with_for_update())
    if payload.cooked:
        recipe = owned_recipe(db, user.id, entry.recipe_id)
        week = load_week(db, user.id, week_start)
        amounts = cooking_quantities(
            planned_recipe(recipe, entry.servings),
            [
                planned_recipe(row.recipe, row.servings)
                for row in week.entries
                if row.consumed is not None
            ],
            week.consumed_quantities(),
        )
        stocks = {
            stock.ingredient_id: stock
            for stock in db.scalars(
                select(PantryStock)
                .where(
                    PantryStock.owner_id == user.id,
                    PantryStock.ingredient_id.in_(amounts),
                )
                .order_by(PantryStock.ingredient_id)
                .with_for_update()
            )
        }
        missing = [
            line.ingredient.name
            for line in recipe.ingredients
            if line.ingredient_id in amounts
            and (
                line.ingredient_id not in stocks
                or stocks[line.ingredient_id].quantity < amounts[line.ingredient_id]
            )
        ]
        if missing:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Для приготовления не хватает продуктов: {', '.join(missing)}.",
            )
        for ingredient_id, amount in amounts.items():
            stock = stocks[ingredient_id]
            stock.quantity -= amount
            if stock.quantity == 0:
                db.delete(stock)
        entry.consumed = {str(key): str(value) for key, value in amounts.items()}
    else:
        for ingredient_id, amount in sorted((entry.consumed or {}).items()):
            quantity = Decimal(amount)
            db.execute(
                insert(PantryStock)
                .values(
                    owner_id=user.id,
                    ingredient_id=int(ingredient_id),
                    quantity=quantity,
                )
                .on_conflict_do_update(
                    index_elements=[PantryStock.owner_id, PantryStock.ingredient_id],
                    set_={"quantity": PantryStock.quantity + quantity},
                )
            )
        entry.consumed = None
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
    if payload.suggestion is None:
        return save_week(db, user.id, week_start)

    # Inference and user confirmation happen outside the transaction. Revalidate
    # the proposed slots, including price changes elsewhere in the weekly cart.
    db.flush()
    week = load_week(db, user.id, week_start)
    response = week_read(week, week_start)
    added = [row for row in response.entries if (row.date, row.meal) in slots]
    invalid_ids = {violation.entry_id for violation in response.violations}
    preview = payload.suggestion
    limits = [limit for limit in (week.budget, preview.budget) if limit is not None]
    pantry, purchases = shopping_inputs(
        db, user.id, week_start, week.consumed_quantities()
    )
    shopping = calculate_shopping(
        week.planned_recipes(), pantry, purchases, min(limits, default=None)
    )
    if (
        any(row.id in invalid_ids or row.meal != row.recipe.meal for row in added)
        or shopping.over_budget
        or (limits and shopping.unpriced_items)
        or shopping.weekly_total != preview.estimated_total
        or shopping.unpriced_items != preview.unpriced_items
    ):
        raise HTTPException(409, "Изменились условия подбора. Подберите меню заново.")
    db.commit()
    return response
