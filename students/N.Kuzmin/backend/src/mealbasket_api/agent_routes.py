from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from ag_ui.core import (
    CustomEvent,
    RunAgentInput,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
)
from ag_ui.encoder import EventEncoder
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from mealbasket_api.agent import Candidate, propose_menu
from mealbasket_api.calculations import planned_recipe
from mealbasket_api.catalog import accepted_diets
from mealbasket_api.dependencies import CurrentUser, Db
from mealbasket_api.models import Recipe, RecipeIngredient
from mealbasket_api.schemas import InputModel, Meal, Servings, WeekStart
from mealbasket_api.shopping import shopping_inputs
from mealbasket_api.weeks import load_week

router = APIRouter()


class AgentState(InputModel):
    week_start: WeekStart
    meal: Meal = Meal.DINNER
    servings: Servings = 2


class SuggestedEntry(BaseModel):
    date: date
    meal: Meal
    recipe_id: int
    title: str
    servings: int


class MenuSuggestion(BaseModel):
    entries: list[SuggestedEntry]
    estimated_total: Decimal
    budget: Decimal | None
    unpriced_items: int


@router.post("/agent", response_class=StreamingResponse)
def run_agent(run: RunAgentInput, db: Db, user: CurrentUser) -> StreamingResponse:
    try:
        state = AgentState.model_validate(run.state)
    except ValidationError as error:
        raise HTTPException(
            422, "Проверьте дату недели, приём пищи и количество порций"
        ) from error

    week = load_week(db, user.id, state.week_start)
    taken = {entry.menu_date for entry in week.entries if entry.meal == state.meal}
    days = [state.week_start + timedelta(days=offset) for offset in range(7)]
    free_days = [day for day in days if day not in taken]
    query = select(Recipe).where(
        Recipe.owner_id == user.id,
        Recipe.meal == state.meal,
        Recipe.diet.in_(accepted_diets(week.diet)),
    )
    if week.excluded_ingredient_ids:
        query = query.where(
            ~Recipe.ingredients.any(
                RecipeIngredient.ingredient_id.in_(week.excluded_ingredient_ids)
            )
        )
    recipes = db.scalars(
        query.options(
            selectinload(Recipe.ingredients).joinedload(RecipeIngredient.ingredient)
        )
        .order_by(Recipe.minutes, Recipe.id)
        .limit(60)
    ).all()
    candidates = [
        Candidate(recipe.id, recipe.title, planned_recipe(recipe, state.servings))
        for recipe in recipes
    ]
    current = [
        Candidate(
            entry.recipe.id,
            entry.recipe.title,
            planned_recipe(entry.recipe, entry.servings),
        )
        for entry in week.entries
    ]
    pantry, purchases = shopping_inputs(db, user.id, state.week_start, week)
    db.rollback()
    proposal = propose_menu(
        free_days=free_days,
        candidates=candidates,
        current=current,
        pantry=pantry,
        purchases=purchases,
        budget=week.budget,
    )
    suggestion = MenuSuggestion(
        entries=[
            SuggestedEntry(
                date=day,
                meal=state.meal,
                recipe_id=candidate.recipe_id,
                title=candidate.title,
                servings=state.servings,
            )
            for day, candidate in proposal.choices
        ],
        estimated_total=proposal.shopping.weekly_total,
        budget=week.budget,
        unpriced_items=proposal.shopping.unpriced_items,
    )
    if not free_days:
        message = "Все дни для выбранного приёма пищи уже заполнены."
    elif not recipes:
        message = "В каталоге нет блюд, подходящих под настройки недели."
    elif not suggestion.entries:
        message = "Для свободных дней не нашлось блюд с подтверждённой стоимостью в рамках бюджета."
    elif len(suggestion.entries) < len(free_days):
        message = f"В рамках бюджета удалось заполнить {len(suggestion.entries)} из {len(free_days)} дней."
    else:
        message = (
            "Меню для свободных дней готово. Проверьте блюда и добавьте их в план."
        )

    return StreamingResponse(
        _events(run, message, suggestion),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _events(
    run: RunAgentInput, message: str, suggestion: MenuSuggestion
) -> Iterator[str]:
    encoder = EventEncoder()
    message_id = str(uuid4())
    yield encoder.encode(RunStartedEvent(thread_id=run.thread_id, run_id=run.run_id))
    yield encoder.encode(TextMessageStartEvent(message_id=message_id, role="assistant"))
    yield encoder.encode(TextMessageContentEvent(message_id=message_id, delta=message))
    yield encoder.encode(TextMessageEndEvent(message_id=message_id))
    yield encoder.encode(
        CustomEvent(name="menu_suggestion", value=suggestion.model_dump(mode="json"))
    )
    yield encoder.encode(RunFinishedEvent(thread_id=run.thread_id, run_id=run.run_id))
