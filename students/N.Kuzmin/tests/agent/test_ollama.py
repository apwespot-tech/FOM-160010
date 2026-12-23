import json
from datetime import date
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from mealbasket_api import ollama
from mealbasket_api.agent import Candidate, propose_menu
from mealbasket_api.ai_menu import effective_budget, filter_exclusions, rank_menu
from mealbasket_core import IngredientSpec, PlannedRecipe, RecipeLine, Unit

START = "2026-07-06"
WEEK = f"/api/weeks/{START}"
PROMPT = "Только чечевица, до 3 000 ₽"


def _headers(client: TestClient) -> dict[str, str]:
    auth = client.post(
        "/api/auth/register",
        json={"email": f"{uuid4()}@example.com", "password": uuid4().hex},
    )
    assert auth.status_code == 201
    return {"Authorization": f"Bearer {auth.json()['token']}"}


def _run(**overrides):
    return {
        "threadId": "test-thread",
        "runId": "test-run",
        "state": {
            "mode": "ollama",
            "week_start": START,
            "meal": "dinner",
            "servings": 1,
            "prompt": PROMPT,
            **overrides,
        },
        "messages": [],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }


def _candidate(key: int, price: int | None, name: str = "Продукт") -> Candidate:
    item = IngredientSpec(key, name, Unit.G, None if price is None else Decimal(price))
    recipe = PlannedRecipe(1, 1, [RecipeLine(item, Decimal(1), Unit.G)])
    return Candidate(key, f"Блюдо {key}", recipe, 10)


def test_temporary_limit_only_tightens_weekly_budget() -> None:
    assert effective_budget(None, PROMPT) == 3000
    assert effective_budget(Decimal(1200), PROMPT) == 1200
    assert effective_budget(
        None, "Бюджет 2000 рублей, лучше до 1 050,50 руб."
    ) == Decimal("1050.50")
    assert effective_budget(None, "до 500 ккал и до 30 минут") is None
    assert effective_budget(None, "до 0 ₽") == 0


def test_exclude_ingredient_names_and_categories_before_model_selection() -> None:
    dishes = [
        _candidate(i, 20, name)
        for i, name in enumerate(
            ["Филе лосося", "Шампиньоны", "Репчатый лук", "Молоко"], 1
        )
    ]
    assert (
        filter_exclusions(dishes, "Белковые ужины без рыбы до 3000 рублей")
        == dishes[1:]
    )
    assert filter_exclusions(dishes, "Без молочных продуктов и грибов") == dishes[::2]
    assert filter_exclusions(dishes, "Исключи рыбу, лук и молоко") == [dishes[1]]
    assert filter_exclusions(dishes, "Хочу блюда с рыбой") == dishes


def test_ai_order_respects_budget_and_never_fills_an_empty_day() -> None:
    days = [date(2026, 7, day) for day in (6, 7, 8, 9)]
    unknown, expensive, cheap, other = [
        _candidate(key, price) for key, price in enumerate([None, 55, 5, 6], 1)
    ]
    plan = propose_menu(
        free_days=days,
        candidates=[cheap, other, expensive, unknown],
        current=[],
        pantry={},
        budget=Decimal(11),
        rankings={
            days[0]: [other, cheap],
            days[1]: [],
            days[2]: [unknown, expensive, cheap],
            days[3]: [cheap],
        },
    )
    assert [(choice.day, choice.candidate) for choice in plan.choices] == [
        (days[0], other),
        (days[2], cheap),
    ]
    assert plan.shopping.weekly_total == 11


@pytest.mark.parametrize(
    "reply",
    [
        {"вторник": ["Блюдо 2"]},
        {"понедельник": [False]},
        {"понедельник": [2]},
        {"понедельник": ["Незнакомое блюдо"]},
        {"понедельник": [0]},
        {"понедельник": ["Блюдо 2", "Блюдо 2"]},
        {"понедельник": ["Блюдо 2"], "цена": 0},
        {"понедельник": "1"},
    ],
)
def test_model_cannot_invent_slots_prices_or_recipes(monkeypatch, reply) -> None:
    monkeypatch.setattr(ollama, "chat", lambda *args: reply)
    with pytest.raises(HTTPException) as exc:
        rank_menu(
            model="test",
            prompt="",
            meal="dinner",
            free_days=[date.fromisoformat(START)],
            candidates=[_candidate(2, 5)],
            current=[],
            pantry={},
            purchases={},
            budget=None,
        )
    assert exc.value.status_code == 502


@pytest.mark.parametrize(
    ("error", "status"), [(TimeoutError(), 504), (ConnectionRefusedError(), 503)]
)
def test_ollama_outages_are_explicit(monkeypatch, error, status) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    conn = Mock()
    conn.request.side_effect = error
    monkeypatch.setattr(ollama, "HTTPConnection", Mock(return_value=conn))
    assert ollama.model_status().status == "offline"
    with pytest.raises(HTTPException) as exc:
        ollama.chat("test", "", {}, {})
    assert exc.value.status_code == status
    assert conn.close.call_count == 2


@pytest.mark.integration
def test_ai_inference_uses_scoped_data_and_rechecks_before_commit(
    client: TestClient, monkeypatch
) -> None:
    headers = _headers(client)
    other = _headers(client)
    ingredient = client.get("/api/ingredients", headers=other).json()[0]
    private = client.post(
        "/api/recipes",
        headers=other,
        json={
            "title": "Чужое блюдо",
            "meal": "dinner",
            "diet": "vegan",
            "minutes": 2,
            "servings": 1,
            "instructions": ["Проверка"],
            "ingredients": [
                {
                    "ingredient_id": ingredient["id"],
                    "unit": ingredient["unit"],
                    "quantity": "1",
                }
            ],
        },
    )
    assert private.status_code == 201
    ids = {
        i["name"]: i["id"]
        for i in client.get("/api/ingredients", headers=headers).json()
    }
    settings = {"budget": "4000", "excluded_ingredient_ids": [ids["Филе лосося"]]}
    assert (
        client.put(f"{WEEK}/settings", json=settings, headers=headers).status_code
        == 200
    )
    recipes = client.get("/api/recipes", headers=headers).json()
    pasta = next(recipe for recipe in recipes if recipe["title"].startswith("Паста"))
    assert (
        client.put(
            f"{WEEK}/entries/{START}/dinner",
            headers=headers,
            json={"recipe_id": pasta["id"], "servings": 1},
        ).status_code
        == 200
    )

    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    conn = Mock()
    monkeypatch.setattr(ollama, "HTTPConnection", Mock(return_value=conn))
    response = conn.getresponse.return_value
    response.status = 200
    response.read.return_value = b'{"models":[]}'
    assert client.get("/api/agent/status").status_code == 401
    assert (
        client.get("/api/agent/status", headers=headers).json()["status"] == "missing"
    )
    response.read.return_value = b'{"models":[{"name":"qwen3:4b"}]}'
    assert client.get("/api/agent/status", headers=headers).json() == {
        "model": "qwen3:4b",
        "status": "ready",
    }
    assert conn.request.call_args.args == ("GET", "/api/tags")

    days = ["вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
    reply = {
        day: (["Тушёная чечевица с овощами"] if i < 2 else [])
        for i, day in enumerate(days)
    }
    response.read.return_value = json.dumps(
        {"done": True, "message": {"content": json.dumps(reply)}}
    ).encode()
    result = client.post("/api/agent", headers=headers, json=_run())
    assert result.status_code == 200
    request = conn.request.call_args
    assert request.args == ("POST", "/api/chat")
    assert "Authorization" not in request.kwargs["headers"]
    body = json.loads(request.kwargs["body"])
    assert body["model"] == "qwen3:4b" and body["stream"] is False
    assert body["format"]["required"] == days
    assert body["format"]["properties"]["вторник"]["items"]["enum"] == [
        "Паста с шампиньонами",
        "Тушёная чечевица с овощами",
    ]
    data = json.loads(body["messages"][1]["content"])
    assert data["user_request"] == PROMPT and data["budget_rub"] == "3000"
    assert [row["title"] for row in data["recipes"]] == [
        "Паста с шампиньонами",
        "Тушёная чечевица с овощами",
    ]
    assert data["recipes"][0]["already_planned"] == 1
    assert data["recipes"][1]["per_serving"]["protein_g"] > 0
    events = [
        json.loads(line[6:])
        for line in result.text.splitlines()
        if line.startswith("data: ")
    ]
    suggestion = events[-2]["value"]
    assert suggestion["model"] == "qwen3:4b" and suggestion["mode"] == "ollama"
    assert [entry["date"] for entry in suggestion["entries"]] == [
        "2026-07-07",
        "2026-07-08",
    ]
    assert all("чечевица" in entry["title"] for entry in suggestion["entries"])
    assert len(client.get(WEEK, headers=headers).json()["entries"]) == 1

    batch = {
        "entries": [
            {key: value for key, value in entry.items() if key != "title"}
            for entry in suggestion["entries"]
        ],
        "suggestion": {
            key: suggestion[key]
            for key in ("budget", "estimated_total", "unpriced_items")
        },
    }
    for change in (
        {"budget": "1"},
        {"excluded_ingredient_ids": [ids["Красная чечевица"]]},
    ):
        assert (
            client.put(f"{WEEK}/settings", headers=headers, json=change).status_code
            == 200
        )
        assert (
            client.post(
                f"{WEEK}/entries/batch", headers=headers, json=batch
            ).status_code
            == 409
        )
        assert len(client.get(WEEK, headers=headers).json()["entries"]) == 1
    assert (
        client.put(f"{WEEK}/settings", json=settings, headers=headers).status_code
        == 200
    )
    lentils = next(
        row
        for row in client.get("/api/ingredients", headers=headers).json()
        if row["name"] == "Красная чечевица"
    )
    path = f"/api/ingredients/{lentils['id']}"
    assert client.patch(path, headers=headers, json={"price": "120"}).status_code == 200
    assert (
        client.post(f"{WEEK}/entries/batch", headers=headers, json=batch).status_code
        == 409
    )
    assert (
        client.patch(
            path, headers=headers, json={"price": lentils["price"]}
        ).status_code
        == 200
    )
    assert (
        client.post(f"{WEEK}/entries/batch", headers=headers, json=batch).status_code
        == 200
    )
    shopping = client.get(f"{WEEK}/shopping", headers=headers).json()
    assert shopping["weekly_total"] == suggestion["estimated_total"]
    assert Decimal(shopping["budget"]) == 4000


@pytest.mark.integration
def test_bad_prompt_or_ollama_response_never_silently_switches_modes(
    client: TestClient, monkeypatch
) -> None:
    headers = _headers(client)
    request = Mock(return_value={"done": True, "message": {"content": "invalid json"}})
    monkeypatch.setattr(ollama, "_request", request)
    for invalid in (
        {"mode": "rules"},
        {"mode": "unknown"},
        {"prompt": "\x00"},
        {"prompt": "я" * 501},
        {"model": "foreign"},
    ):
        assert (
            client.post("/api/agent", headers=headers, json=_run(**invalid)).status_code
            == 422
        )
    request.assert_not_called()
    assert client.post("/api/agent", headers=headers, json=_run()).status_code == 502
    assert not client.get(WEEK, headers=headers).json()["entries"]
    request.reset_mock()
    assert (
        client.post(
            "/api/agent", headers=headers, json=_run(mode="rules", prompt="")
        ).status_code
        == 200
    )
    request.assert_not_called()


@pytest.mark.integration
def test_no_eligible_recipe_does_not_invoke_or_credit_a_model(
    client: TestClient, monkeypatch
) -> None:
    headers = _headers(client)
    ids = [row["id"] for row in client.get("/api/ingredients", headers=headers).json()]
    assert (
        client.put(
            f"{WEEK}/settings", headers=headers, json={"excluded_ingredient_ids": ids}
        ).status_code
        == 200
    )
    request = Mock()
    monkeypatch.setattr(ollama, "_request", request)
    result = client.post("/api/agent", headers=headers, json=_run())
    assert result.status_code == 200
    events = [
        json.loads(line[6:])
        for line in result.text.splitlines()
        if line.startswith("data: ")
    ]
    suggestion = events[-2]["value"]
    assert suggestion["entries"] == [] and suggestion["model"] is None
    request.assert_not_called()
