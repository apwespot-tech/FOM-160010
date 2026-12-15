import json
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from mealbasket_api.agent import Candidate, propose_menu
from mealbasket_core import IngredientSpec, PlannedRecipe, RecipeLine, Unit


def _candidate(recipe_id: int, price: str) -> Candidate:
    ingredient = IngredientSpec(
        recipe_id, f"Ингредиент {recipe_id}", Unit.G, Decimal(price)
    )
    line = RecipeLine(ingredient, Decimal(1), Unit.G)
    return Candidate(recipe_id, f"Рецепт {recipe_id}", PlannedRecipe(1, 1, [line]))


def test_menu_fills_more_days_when_budget_limits_variety() -> None:
    days = [date(2026, 7, day) for day in (6, 7, 8)]
    proposal = propose_menu(
        free_days=days,
        candidates=[_candidate(1, "6"), _candidate(2, "8")],
        current=[],
        pantry={},
        budget=Decimal(19),
    )
    assert [choice.day for choice in proposal.choices] == days
    assert [choice.candidate.recipe_id for choice in proposal.choices] == [1, 1, 1]
    assert proposal.shopping.estimated_total == Decimal(18)


@pytest.mark.integration
def test_agent_streams_scoped_menu_with_budget_and_exclusions(
    client: TestClient,
) -> None:
    auth = client.post(
        "/api/auth/register",
        json={
            "email": "assistant-check@example.com",
            "password": "a-local-test-password",
        },
    )
    assert auth.status_code == 201
    headers = {"Authorization": f"Bearer {auth.json()['token']}"}
    starter = client.get("/api/ingredients", headers=headers).json()
    ingredient = client.post(
        "/api/ingredients",
        headers=headers,
        json={
            "name": "Крупа для проверки",
            "unit": "g",
            "price": "10",
            "price_quantity": "10",
        },
    )
    assert ingredient.status_code == 201
    ingredient_id = ingredient.json()["id"]
    recipe = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Крупа на ужин",
            "meal": "dinner",
            "diet": "vegan",
            "servings": 1,
            "minutes": 10,
            "instructions": ["Сварить крупу."],
            "ingredients": [
                {"ingredient_id": ingredient_id, "quantity": "10", "unit": "g"}
            ],
        },
    )
    assert recipe.status_code == 201
    recipe_id = recipe.json()["id"]
    week_path = "/api/weeks/2026-07-06"
    settings = client.put(
        f"{week_path}/settings",
        headers=headers,
        json={
            "budget": "40",
            "diet": "vegan",
            "excluded_ingredient_ids": [item["id"] for item in starter],
        },
    )
    assert settings.status_code == 200
    stock = client.put(
        f"/api/pantry/{ingredient_id}",
        headers=headers,
        json={"quantity": "10", "unit": "g"},
    )
    assert stock.status_code == 200
    saved = client.put(
        f"{week_path}/entries/2026-07-06/dinner",
        headers=headers,
        json={"recipe_id": recipe_id, "servings": 1},
    )
    assert saved.status_code == 200

    run = {
        "threadId": "test-thread",
        "runId": "test-run",
        "state": {"week_start": "2026-07-06", "meal": "dinner", "servings": 1},
        "messages": [],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    assert client.post("/api/agent", json=run).status_code == 401
    response = client.post("/api/agent", headers=headers, json=run)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert events[0]["threadId"] == "test-thread"
    assert [event["type"] for event in events] == [
        "RUN_STARTED",
        "TEXT_MESSAGE_START",
        "TEXT_MESSAGE_CONTENT",
        "TEXT_MESSAGE_END",
        "CUSTOM",
        "RUN_FINISHED",
    ]
    assert events[-1]["runId"] == "test-run"
    assert events[-2]["name"] == "menu_suggestion"
    suggestion = events[-2]["value"]
    assert Decimal(suggestion["estimated_total"]) == Decimal(40)
    assert [entry["date"] for entry in suggestion["entries"]] == [
        f"2026-07-{day:02d}" for day in range(7, 11)
    ]
    assert {entry["recipe_id"] for entry in suggestion["entries"]} == {recipe_id}
    assert len(client.get(week_path, headers=headers).json()["entries"]) == 1
