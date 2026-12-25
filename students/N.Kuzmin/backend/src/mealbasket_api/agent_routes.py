from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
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
from pydantic import AfterValidator, BaseModel, StringConstraints, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from mealbasket_api import ollama
from mealbasket_api.agent import Candidate, propose_menu
from mealbasket_api.ai_menu import effective_budget, filter_exclusions, rank_menu
from mealbasket_api.calculations import planned_recipe, shopping_inputs
from mealbasket_api.catalog import accepted_diets
from mealbasket_api.dependencies import CurrentUser, Db
from mealbasket_api.models import Recipe, RecipeIngredient
from mealbasket_api.schemas import (
    InputModel,
    Meal,
    Servings,
    WeekStart,
    no_null_characters,
)
from mealbasket_api.weeks import load_week

router = APIRouter()
Mode = Literal["rules", "ollama"]


class AgentState(InputModel):
    week_start: WeekStart
    meal: Meal = Meal.DINNER
    servings: Servings = 2
    mode: Mode = "rules"
    prompt: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=500),
        AfterValidator(no_null_characters),
    ] = ""


class SuggestedEntry(BaseModel):
    date: date
    meal: Meal
    recipe_id: int
    title: str
    servings: int


class MenuSuggestion(BaseModel):
    mode: Mode
    model: str | None
    entries: list[SuggestedEntry]
    estimated_total: Decimal
    budget: Decimal | None
    unpriced_items: int


@router.get("/agent/status")
def agent_status(db: Db, _user: CurrentUser) -> ollama.ModelStatus:
    db.rollback()
    return ollama.model_status()


@router.post("/agent", response_class=StreamingResponse)
def run_agent(run: RunAgentInput, db: Db, user: CurrentUser) -> StreamingResponse:
    try:
        state = AgentState.model_validate(run.state)
    except ValidationError as error:
        raise HTTPException(
            422, "Проверьте неделю, приём пищи, порции и пожелания (до 500 символов)."
        ) from error
    if state.mode == "rules" and state.prompt:
        raise HTTPException(422, "Для подбора по пожеланиям выберите ИИ.")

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
        Candidate(
            recipe.id,
            recipe.title,
            planned_recipe(recipe, state.servings),
            recipe.minutes,
        )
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
    pantry, purchases = shopping_inputs(
        db, user.id, state.week_start, week.consumed_quantities()
    )
    db.rollback()
    budget = effective_budget(week.budget, state.prompt)
    if state.mode == "ollama":
        candidates = filter_exclusions(candidates, state.prompt)
    model = None
    rankings = None
    if state.mode == "ollama" and free_days and candidates:
        model = ollama.model_name()
        rankings = rank_menu(
            model=model,
            prompt=state.prompt,
            meal=state.meal,
            free_days=free_days,
            candidates=candidates,
            current=current,
            pantry=pantry,
            purchases=purchases,
            budget=budget,
        )
    proposal = propose_menu(
        free_days=free_days,
        candidates=candidates,
        current=current,
        pantry=pantry,
        purchases=purchases,
        budget=budget,
        rankings=rankings,
    )
    suggestion = MenuSuggestion(
        mode=state.mode,
        model=model,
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
        budget=budget,
        unpriced_items=proposal.shopping.unpriced_items,
    )
    if not free_days:
        message = "Все дни для выбранного приёма пищи уже заполнены."
    elif not recipes:
        message = "В каталоге нет блюд, подходящих под настройки недели."
    elif not candidates:
        message = "Все подходящие блюда содержат продукты из ваших исключений."
    elif rankings is not None and not any(rankings.values()):
        message = (
            "Модель не нашла подходящих блюд. Уточните пожелания или добавьте рецепты."
        )
    elif not suggestion.entries:
        message = "Для свободных дней не нашлось блюд с подтверждённой стоимостью в рамках бюджета."
    elif len(suggestion.entries) < len(free_days):
        message = f"С учётом ограничений удалось заполнить {len(suggestion.entries)} из {len(free_days)} дней."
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
