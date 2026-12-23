from decimal import Decimal
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration

WEEK = "/api/weeks/2026-02-02"
MONDAY = "2026-02-02"
TUESDAY = "2026-02-03"
WEDNESDAY = "2026-02-04"


def _register(client: TestClient) -> tuple[dict[str, str], dict[str, str]]:
    credentials = {
        "email": f"basket-{uuid4().hex}@example.com",
        "password": token_urlsafe(24),
    }
    response = client.post("/api/auth/register", json=credentials)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["user"]["email"] == credentials["email"]
    return credentials, {"Authorization": f"Bearer {data['token']}"}


def _ingredient(client: TestClient, headers: dict[str, str]) -> int:
    response = client.post(
        "/api/ingredients",
        json={
            "name": "Тестовый рис",
            "unit": "g",
            "price": "500.00",
            "price_quantity": "1000",
            "kcal": "300",
            "protein": "7",
            "fat": "1",
            "carbs": "80",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _recipe_payload(
    ingredient: int,
    *,
    title: str = "Запеканка с рисом",
    meal: str = "lunch",
    diet: str = "vegetarian",
    servings: int = 2,
    minutes: int = 20,
    quantity: str = "0.3",
    unit: str = "kg",
) -> dict[str, object]:
    return {
        "title": title,
        "description": "Простой рецепт из риса",
        "meal": meal,
        "diet": diet,
        "servings": servings,
        "minutes": minutes,
        "instructions": ["Промойте рис.", "Тушите под крышкой до готовности."],
        "ingredients": [
            {"ingredient_id": ingredient, "quantity": quantity, "unit": unit}
        ],
    }


def _create_recipe(
    client: TestClient, headers: dict[str, str], payload: dict[str, object]
) -> int:
    response = client.post("/api/recipes", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _plan_recipe(
    client: TestClient,
    headers: dict[str, str],
    date: str,
    meal: str,
    recipe: int,
    servings: int,
) -> None:
    response = client.put(
        f"{WEEK}/entries/{date}/{meal}",
        json={"recipe_id": recipe, "servings": servings},
        headers=headers,
    )
    assert response.status_code == 200, response.text


def test_registration_login_and_session_revocation(client: TestClient) -> None:
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/recipes").status_code == 401
    credentials, registration_headers = _register(client)

    short_password = token_urlsafe(4)
    bad_registration = client.post(
        "/api/auth/register", json={**credentials, "password": short_password}
    )
    assert bad_registration.status_code == 422
    assert short_password not in bad_registration.text
    assert client.post("/api/auth/register", json=credentials).status_code == 409
    wrong = {**credentials, "password": token_urlsafe(24)}
    assert client.post("/api/auth/login", json=wrong).status_code == 401

    login = client.post("/api/auth/login", json=credentials)
    assert login.status_code == 200, login.text
    data = login.json()
    login_headers = {"Authorization": f"Bearer {data['token']}"}
    user = client.get("/api/auth/me", headers=login_headers)
    assert user.status_code == 200
    assert user.json() == data["user"]

    assert client.post("/api/auth/logout", headers=login_headers).status_code == 204
    assert client.get("/api/auth/me", headers=login_headers).status_code == 401
    assert client.get("/api/auth/me", headers=registration_headers).status_code == 200


def test_household_and_cooking_preserve_purchase_history(client: TestClient) -> None:
    _, headers = _register(client)
    household = client.put(
        "/api/auth/household", json={"household_size": 3}, headers=headers
    )
    assert household.status_code == 200, household.text
    assert client.get("/api/auth/me", headers=headers).json()["household_size"] == 3
    assert (
        client.put(
            "/api/auth/household", json={"household_size": 0}, headers=headers
        ).status_code
        == 422
    )

    rice = _ingredient(client, headers)
    payload = _recipe_payload(rice, quantity="100", unit="g")
    recipe = _create_recipe(client, headers, payload)
    summary = client.get(f"/api/recipes/{recipe}", headers=headers).json()
    assert Decimal(summary["ingredient_quantities"][str(rice)]) == Decimal(100)
    _plan_recipe(client, headers, MONDAY, "lunch", recipe, 2)
    cooked_path = f"{WEEK}/entries/{MONDAY}/lunch/cooked"
    assert (
        client.put(cooked_path, json={"cooked": True}, headers=headers).status_code
        == 409
    )
    bought = client.put(
        f"{WEEK}/shopping/{rice}", json={"purchased": True}, headers=headers
    )
    assert bought.status_code == 200, bought.text
    _plan_recipe(client, headers, TUESDAY, "dinner", recipe, 10)
    item = client.get(f"{WEEK}/shopping", headers=headers).json()["items"][0]
    assert Decimal(item["purchased_quantity"]) == 1000
    assert Decimal(item["remaining"]) == 0

    # Increase the second recipe beyond the first package.
    _plan_recipe(client, headers, TUESDAY, "dinner", recipe, 20)
    item = client.get(f"{WEEK}/shopping", headers=headers).json()["items"][0]
    assert item["purchased_package_count"] == 1
    assert item["remaining_package_count"] == 1
    assert Decimal(item["remaining"]) == 100

    cooked = client.put(cooked_path, json={"cooked": True}, headers=headers)
    assert cooked.status_code == 200, cooked.text
    assert cooked.json()["entries"][0]["cooked"] is True
    assert (
        client.put(cooked_path, json={"cooked": True}, headers=headers).status_code
        == 200
    )
    stock = next(
        row
        for row in client.get("/api/pantry", headers=headers).json()
        if row["ingredient_id"] == rice
    )
    assert Decimal(stock["quantity"]) == 900
    item = client.get(f"{WEEK}/shopping", headers=headers).json()["items"][0]
    assert Decimal(item["remaining"]) == 100
    assert (
        client.delete(f"{WEEK}/entries/{MONDAY}/lunch", headers=headers).status_code
        == 409
    )
    assert client.delete(f"/api/recipes/{recipe}", headers=headers).status_code == 409
    assert (
        client.put(
            f"{WEEK}/shopping/{rice}", json={"purchased": False}, headers=headers
        ).status_code
        == 409
    )
    undone = client.put(cooked_path, json={"cooked": False}, headers=headers)
    assert undone.status_code == 200, undone.text
    stock = next(
        row
        for row in client.get("/api/pantry", headers=headers).json()
        if row["ingredient_id"] == rice
    )
    assert Decimal(stock["quantity"]) == 1000


def test_delete_ingredient_removes_it_from_catalog_and_stock(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    stock = client.put(
        f"/api/pantry/{rice}",
        json={"quantity": "350", "unit": "g"},
        headers=headers,
    )
    assert stock.status_code == 200, stock.text

    deleted = client.delete(f"/api/ingredients/{rice}", headers=headers)

    assert deleted.status_code == 204, deleted.text
    assert all(
        ingredient["id"] != rice
        for ingredient in client.get("/api/ingredients", headers=headers).json()
    )
    assert all(
        item["ingredient_id"] != rice
        for item in client.get("/api/pantry", headers=headers).json()
    )
    assert client.delete(f"/api/ingredients/{rice}", headers=headers).status_code == 404


def test_delete_ingredient_is_blocked_while_a_recipe_uses_it(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    _create_recipe(client, headers, _recipe_payload(rice, title="Рисовая каша"))

    deleted = client.delete(f"/api/ingredients/{rice}", headers=headers)

    assert deleted.status_code == 409, deleted.text
    assert "Рисовая каша" in deleted.json()["detail"]
    assert any(
        ingredient["id"] == rice
        for ingredient in client.get("/api/ingredients", headers=headers).json()
    )


def test_recalculates_basket_after_servings_change(client: TestClient) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    lunch = _create_recipe(client, headers, _recipe_payload(rice))
    dinner = _create_recipe(
        client,
        headers,
        _recipe_payload(
            rice,
            title="Рис с зеленью",
            meal="dinner",
            diet="vegan",
            servings=1,
            quantity="25",
            unit="g",
        ),
    )
    stock = client.put(
        f"/api/pantry/{rice}", json={"quantity": "0.101", "unit": "kg"}, headers=headers
    )
    assert stock.status_code == 200, stock.text
    assert stock.json()["unit"] == "g"
    assert Decimal(stock.json()["quantity"]) == Decimal(101)
    settings = client.put(
        f"{WEEK}/settings", json={"budget": "200.00"}, headers=headers
    )
    assert settings.status_code == 200, settings.text
    _plan_recipe(client, headers, MONDAY, "lunch", lunch, 3)
    _plan_recipe(client, headers, TUESDAY, "dinner", dinner, 2)

    shopping = client.get(f"{WEEK}/shopping", headers=headers)
    assert shopping.status_code == 200, shopping.text
    basket = shopping.json()
    (item,) = basket["items"]
    assert item["ingredient_id"] == rice
    assert Decimal(item["required"]) == Decimal(500)
    assert Decimal(item["in_pantry"]) == Decimal(101)
    assert Decimal(item["to_buy"]) == Decimal(399)
    assert Decimal(basket["estimated_total"]) == Decimal("199.50")
    assert Decimal(basket["package_total"]) == Decimal("500.00")
    assert item["package_count"] == 1
    assert Decimal(item["package_quantity"]) == Decimal(1000)
    assert basket["over_budget"] is True

    checked = client.put(
        f"{WEEK}/shopping/{rice}", json={"purchased": True}, headers=headers
    )
    assert checked.status_code == 200, checked.text
    assert checked.json()["items"][0]["purchased"] is True
    assert Decimal(checked.json()["remaining_total"]) == Decimal(0)
    pantry_after_purchase = client.get("/api/pantry", headers=headers).json()
    assert Decimal(
        next(
            row["quantity"]
            for row in pantry_after_purchase
            if row["ingredient_id"] == rice
        )
    ) == Decimal(1101)
    assert client.post(f"{WEEK}/shopping/stock", headers=headers).status_code == 405
    _plan_recipe(client, headers, TUESDAY, "dinner", dinner, 3)

    basket = client.get(f"{WEEK}/shopping", headers=headers).json()
    (item,) = basket["items"]
    assert item["purchased"] is True
    assert Decimal(item["purchased_quantity"]) == Decimal(1000)
    assert Decimal(item["remaining"]) == Decimal(0)
    assert Decimal(basket["estimated_total"]) == Decimal("212.00")
    assert Decimal(basket["package_total"]) == Decimal("500.00")
    assert Decimal(basket["remaining_total"]) == Decimal("0.00")
    assert basket["over_budget"] is True
    plan = client.get(WEEK, headers=headers).json()
    assert plan["nutrition"]["complete"] is True
    assert Decimal(plan["nutrition"]["kcal"]) == Decimal(1575)
    assert Decimal(plan["daily_nutrition"][MONDAY]["kcal"]) == Decimal(1350)
    assert Decimal(plan["daily_nutrition"][TUESDAY]["kcal"]) == Decimal(225)

    cleared = client.put(
        f"{WEEK}/shopping/{rice}", json={"purchased": False}, headers=headers
    )
    assert cleared.status_code == 200, cleared.text
    assert Decimal(cleared.json()["items"][0]["purchased_quantity"]) == Decimal(0)
    pantry_after_uncheck = client.get("/api/pantry", headers=headers).json()
    assert Decimal(
        next(
            row["quantity"]
            for row in pantry_after_uncheck
            if row["ingredient_id"] == rice
        )
    ) == Decimal(101)
    deleted = client.delete(f"{WEEK}/entries/{TUESDAY}/dinner", headers=headers)
    assert deleted.status_code == 200, deleted.text
    assert [entry["date"] for entry in deleted.json()["entries"]] == [MONDAY]


def test_validates_units_and_filters_catalog_and_week_preferences(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    payload = _recipe_payload(rice, title="Рисовая запеканка со специями")
    invalid = client.post(
        "/api/recipes", json=_recipe_payload(rice, unit="l"), headers=headers
    )
    assert invalid.status_code == 422, invalid.text
    invalid = client.put(
        f"/api/pantry/{rice}", json={"quantity": "1", "unit": "pcs"}, headers=headers
    )
    assert invalid.status_code == 422, invalid.text

    recipe = _create_recipe(client, headers, payload)
    detail = client.get(f"/api/recipes/{recipe}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["instructions"] == payload["instructions"]
    assert detail.json()["ingredients"][0]["name"] == "Тестовый рис"

    filters = {"q": "РИСОВАЯ", "meal": "lunch", "diet": "vegetarian", "max_minutes": 20}
    matches = client.get("/api/recipes", params=filters, headers=headers)
    assert matches.status_code == 200, matches.text
    assert [item["id"] for item in matches.json()] == [recipe]
    for changed in ({"exclude": rice}, {"max_minutes": 19}, {"diet": "vegan"}):
        excluded = client.get(
            "/api/recipes", params={**filters, **changed}, headers=headers
        )
        assert excluded.status_code == 200, excluded.text
        assert excluded.json() == []

    assert client.get("/api/weeks/2026-02-03", headers=headers).status_code == 422
    wrong_week = client.put(
        f"{WEEK}/entries/2026-02-09/lunch",
        json={"recipe_id": recipe, "servings": 2},
        headers=headers,
    )
    assert wrong_week.status_code == 422, wrong_week.text
    _plan_recipe(client, headers, MONDAY, "lunch", recipe, 2)
    settings = client.put(
        f"{WEEK}/settings",
        json={"diet": "vegan", "excluded_ingredient_ids": [rice]},
        headers=headers,
    )
    assert settings.status_code == 200, settings.text
    week = settings.json()
    assert {item["entry_id"] for item in week["violations"]} == {
        week["entries"][0]["id"]
    }
    assert {item["reason"] for item in week["violations"]} == {"diet", "ingredient"}


def test_recipe_updates_deletes_and_exposes_card_estimates(client: TestClient) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    payload = _recipe_payload(rice, title="Рисовая основа")
    recipe_id = _create_recipe(client, headers, payload)

    summaries = client.get("/api/recipes", headers=headers)
    assert summaries.status_code == 200, summaries.text
    summary = next(item for item in summaries.json() if item["id"] == recipe_id)
    assert summary["ingredient_ids"] == [rice]
    assert Decimal(summary["kcal_per_serving"]) == Decimal(450)
    assert Decimal(summary["estimated_cost_per_serving"]) == Decimal(75)
    by_ingredient = client.get(f"/api/recipes?ingredient={rice}", headers=headers)
    assert [item["id"] for item in by_ingredient.json()] == [recipe_id]

    updated_payload = {**payload, "title": "Рисовая основа с овощами"}
    updated_payload["ingredients"] = [
        {"ingredient_id": rice, "quantity": "0.4", "unit": "kg"}
    ]
    updated = client.put(
        f"/api/recipes/{recipe_id}", json=updated_payload, headers=headers
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Рисовая основа с овощами"

    _plan_recipe(client, headers, MONDAY, "lunch", recipe_id, 2)
    moved = client.post(
        f"{WEEK}/entries/{MONDAY}/lunch/move",
        json={"target_date": TUESDAY, "target_meal": "dinner"},
        headers=headers,
    )
    assert moved.status_code == 200, moved.text
    assert [(entry["date"], entry["meal"]) for entry in moved.json()["entries"]] == [
        (TUESDAY, "dinner")
    ]
    _plan_recipe(client, headers, MONDAY, "lunch", recipe_id, 2)
    conflict = client.post(
        f"{WEEK}/entries/{MONDAY}/lunch/move",
        json={"target_date": TUESDAY, "target_meal": "dinner"},
        headers=headers,
    )
    assert conflict.status_code == 409, conflict.text
    assert len(client.get(WEEK, headers=headers).json()["entries"]) == 2
    deleted = client.delete(f"/api/recipes/{recipe_id}", headers=headers)
    assert deleted.status_code == 204, deleted.text
    assert client.get(WEEK, headers=headers).json()["entries"] == []


def test_isolates_accounts_and_rejects_an_entire_conflicting_batch(
    client: TestClient,
) -> None:
    _, owner = _register(client)
    _, other = _register(client)
    rice = _ingredient(client, owner)
    lunch = _create_recipe(client, owner, _recipe_payload(rice))
    _plan_recipe(client, owner, MONDAY, "lunch", lunch, 2)
    stock = client.put(
        f"/api/pantry/{rice}", json={"quantity": "100", "unit": "g"}, headers=owner
    )
    assert stock.status_code == 200, stock.text
    bought = client.put(
        f"{WEEK}/shopping/{rice}", json={"purchased": True}, headers=owner
    )
    assert bought.status_code == 200, bought.text

    assert all(
        item["id"] != rice
        for item in client.get("/api/ingredients", headers=other).json()
    )
    assert client.get(f"/api/recipes/{lunch}", headers=other).status_code == 404
    assert (
        client.post(
            "/api/recipes", json=_recipe_payload(rice), headers=other
        ).status_code
        == 404
    )
    foreign_plan = client.put(
        f"{WEEK}/entries/{MONDAY}/lunch",
        json={"recipe_id": lunch, "servings": 2},
        headers=other,
    )
    assert foreign_plan.status_code == 404, foreign_plan.text
    foreign_stock = client.put(
        f"/api/pantry/{rice}", json={"quantity": "50", "unit": "g"}, headers=other
    )
    assert foreign_stock.status_code == 404, foreign_stock.text
    foreign_purchase = client.put(
        f"{WEEK}/shopping/{rice}", json={"purchased": False}, headers=other
    )
    assert foreign_purchase.status_code == 404, foreign_purchase.text
    assert client.get(WEEK, headers=other).json()["entries"] == []
    assert client.get("/api/pantry", headers=other).json() == []
    assert client.get(f"{WEEK}/shopping", headers=other).json()["items"] == []

    entry = {"meal": "lunch", "recipe_id": lunch, "servings": 2}
    entries = [{**entry, "date": TUESDAY}, {**entry, "date": MONDAY}]
    batch = client.post(
        f"{WEEK}/entries/batch", json={"entries": entries}, headers=owner
    )
    assert batch.status_code == 409, batch.text
    week = client.get(WEEK, headers=owner).json()
    assert [item["date"] for item in week["entries"]] == [MONDAY]

    entries[1]["date"] = WEDNESDAY
    applied = client.post(
        f"{WEEK}/entries/batch", json={"entries": entries}, headers=owner
    )
    assert applied.status_code == 200, applied.text
    assert {item["date"] for item in applied.json()["entries"]} == {
        MONDAY,
        TUESDAY,
        WEDNESDAY,
    }


def test_custom_items_belong_to_one_user_and_one_week(client: TestClient) -> None:
    credentials, owner = _register(client)
    _, other = _register(client)
    path = f"{WEEK}/shopping/custom-items"
    assert client.post(path, json={"name": "  "}, headers=owner).status_code == 422
    created = client.post(path, json={"name": "  Чай  "}, headers=owner)
    assert created.status_code == 201
    item = created.json()
    assert item["name"] == "Чай" and item["checked"] is False
    resource = f"{path}/{item['id']}"
    assert client.get(f"{WEEK}/shopping", headers=other).json()["custom_items"] == []
    for url, headers in (
        (resource, other),
        (resource.replace(MONDAY, "2026-02-09"), owner),
    ):
        assert (
            client.patch(url, json={"checked": True}, headers=headers).status_code
            == 404
        )
        assert client.delete(url, headers=headers).status_code == 404
    assert (
        client.patch(resource, json={"checked": "yes"}, headers=owner).status_code
        == 422
    )
    assert (
        client.patch(resource, json={"checked": True}, headers=owner).status_code == 200
    )
    login = client.post("/api/auth/login", json=credentials)
    second_session = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get(f"{WEEK}/shopping", headers=second_session).json()[
        "custom_items"
    ] == [{**item, "checked": True}]
    assert client.delete(resource, headers=owner).status_code == 204
    assert client.get(f"{WEEK}/shopping", headers=owner).json()["custom_items"] == []


def _rice_plan(
    client: TestClient, headers: dict[str, str], pack: int, portions: int
) -> tuple[int, int]:
    rice = _ingredient(client, headers)
    response = client.patch(
        f"/api/ingredients/{rice}",
        json={"price_quantity": pack, "price": 10},
        headers=headers,
    )
    assert response.status_code == 200
    recipe = _create_recipe(
        client, headers, _recipe_payload(rice, servings=1, quantity="100", unit="g")
    )
    _plan_recipe(client, headers, MONDAY, "lunch", recipe, portions)
    return rice, recipe


def test_corrected_stock_reopens_purchase_and_retains_spending(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice, _ = _rice_plan(client, headers, pack=100, portions=1)
    purchase = f"{WEEK}/shopping/{rice}"
    for _ in range(2):
        response = client.put(purchase, json={"purchased": True}, headers=headers)
        assert response.status_code == 200
        assert Decimal(response.json()["purchased_total"]) == 10
    for amount in (40, 0):
        stock = client.put(
            f"/api/pantry/{rice}",
            json={"quantity": amount, "unit": "g"},
            headers=headers,
        )
        assert stock.status_code == 200
        basket = client.get(f"{WEEK}/shopping", headers=headers).json()
        item = basket["items"][0]
        assert Decimal(item["remaining"]) == 100 - amount
        assert not item["purchased"]
        assert (
            Decimal(basket["purchased_total"])
            == Decimal(basket["remaining_total"])
            == 10
        )
        assert Decimal(basket["weekly_total"]) == 20
    bought = client.put(purchase, json={"purchased": True}, headers=headers).json()
    assert Decimal(bought["purchased_total"]) == 20
    assert Decimal(bought["remaining_total"]) == 0
    assert (
        Decimal(client.get("/api/pantry", headers=headers).json()[0]["quantity"]) == 100
    )
    cooked = client.put(
        f"{WEEK}/entries/{MONDAY}/lunch/cooked", json={"cooked": True}, headers=headers
    )
    assert cooked.status_code == 200


def test_undo_after_reset_keeps_a_new_manual_refill(client: TestClient) -> None:
    _, headers = _register(client)
    rice, _ = _rice_plan(client, headers, pack=100, portions=1)
    purchase = f"{WEEK}/shopping/{rice}"
    assert (
        client.put(purchase, json={"purchased": True}, headers=headers).status_code
        == 200
    )
    for quantity in (0, 60):
        response = client.put(
            f"/api/pantry/{rice}",
            json={"quantity": quantity, "unit": "g"},
            headers=headers,
        )
        assert response.status_code == 200
    cleared = client.put(purchase, json={"purchased": False}, headers=headers).json()
    assert Decimal(cleared["items"][0]["remaining"]) == 40
    assert (
        Decimal(client.get("/api/pantry", headers=headers).json()[0]["quantity"]) == 60
    )


def test_spending_survives_smaller_plan_and_removing_last_dish(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice, recipe = _rice_plan(client, headers, pack=100, portions=2)
    assert (
        client.put(f"{WEEK}/settings", json={"budget": 15}, headers=headers).status_code
        == 200
    )
    purchase = f"{WEEK}/shopping/{rice}"
    assert (
        client.put(purchase, json={"purchased": True}, headers=headers).status_code
        == 200
    )
    _plan_recipe(client, headers, MONDAY, "lunch", recipe, 1)
    for remaining_dishes in (1, 0):
        if not remaining_dishes:
            assert (
                client.delete(
                    f"{WEEK}/entries/{MONDAY}/lunch", headers=headers
                ).status_code
                == 200
            )
        basket = client.get(f"{WEEK}/shopping", headers=headers).json()
        assert (
            Decimal(basket["weekly_total"]) == Decimal(basket["purchased_total"]) == 20
        )
        assert basket["over_budget"] is True
        assert len(basket["items"][0]["sources"]) == remaining_dishes
        assert Decimal(basket["remaining_total"]) == 0
    assert client.delete(f"/api/recipes/{recipe}", headers=headers).status_code == 204
    assert client.delete(f"/api/ingredients/{rice}", headers=headers).status_code == 409
    cleared = client.put(purchase, json={"purchased": False}, headers=headers)
    assert cleared.status_code == 200
    assert not cleared.json()["items"] and not cleared.json()["over_budget"]
    assert client.get("/api/pantry", headers=headers).json() == []


def test_next_purchase_uses_new_size_without_repricing_first_batch(
    client: TestClient,
) -> None:
    _, headers = _register(client)
    rice, recipe = _rice_plan(client, headers, pack=500, portions=5)
    purchase = f"{WEEK}/shopping/{rice}"
    assert (
        client.put(purchase, json={"purchased": True}, headers=headers).status_code
        == 200
    )
    price = client.patch(
        f"/api/ingredients/{rice}",
        json={"price": 7, "price_quantity": 300},
        headers=headers,
    )
    assert price.status_code == 200
    _plan_recipe(client, headers, MONDAY, "lunch", recipe, 7)
    basket = client.get(f"{WEEK}/shopping", headers=headers).json()
    assert basket["items"][0]["remaining_package_count"] == 1
    assert Decimal(basket["purchased_total"]) == 10
    assert Decimal(basket["remaining_total"]) == 7
    bought = client.put(purchase, json={"purchased": True}, headers=headers).json()
    assert Decimal(bought["purchased_total"]) == Decimal(basket["weekly_total"]) == 17
    assert bought["items"][0]["purchased_package_count"] == 2
    assert Decimal(bought["items"][0]["purchased_quantity"]) == 800
    assert (
        Decimal(client.get("/api/pantry", headers=headers).json()[0]["quantity"]) == 800
    )
    assert (
        client.put(purchase, json={"purchased": False}, headers=headers).status_code
        == 200
    )
    assert not client.get("/api/pantry", headers=headers).json()


def test_three_cooked_thirds_use_exactly_one_recipe(client: TestClient) -> None:
    _, headers = _register(client)
    rice = _ingredient(client, headers)
    recipe = _create_recipe(
        client, headers, _recipe_payload(rice, servings=3, quantity="100", unit="g")
    )
    assert (
        client.put(
            f"/api/pantry/{rice}",
            json={"quantity": "0.1", "unit": "kg"},
            headers=headers,
        ).status_code
        == 200
    )
    days = (WEDNESDAY, MONDAY, TUESDAY)
    for day in days:
        _plan_recipe(client, headers, day, "lunch", recipe, 1)
    for day in days:
        response = client.put(
            f"{WEEK}/entries/{day}/lunch/cooked", json={"cooked": True}, headers=headers
        )
        assert response.status_code == 200, response.text
        assert (
            Decimal(
                client.get(f"{WEEK}/shopping", headers=headers).json()["items"][0][
                    "remaining"
                ]
            )
            == 0
        )
    assert client.get("/api/pantry", headers=headers).json() == []
    for day in days:
        response = client.put(
            f"{WEEK}/entries/{day}/lunch/cooked",
            json={"cooked": False},
            headers=headers,
        )
        assert response.status_code == 200
    assert (
        Decimal(client.get("/api/pantry", headers=headers).json()[0]["quantity"]) == 100
    )
