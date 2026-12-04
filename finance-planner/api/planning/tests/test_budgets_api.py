from datetime import date
from decimal import Decimal
from http import HTTPStatus
from unittest import mock

from django.db import IntegrityError
import pytest

from finance_planner.testing import JsonSender
from ledger.models import Account, Category
from ledger.tests.factories import make_account, make_operation, make_transfer, read_errors, read_messages
from planning import services
from planning.models import Budget
from users.models import User

pytestmark = pytest.mark.django_db

BUDGETS_URL = "/api/budgets"
COPY_URL = "/api/budgets/copy"
NOVEMBER = date(2026, 11, 1)
DECEMBER = date(2026, 12, 1)


def make_budget(user: User, category: Category, month: date = NOVEMBER, limit_amount: str = "1000.00") -> Budget:
    return Budget.objects.create(user=user, category=category, month=month, limit_amount=Decimal(limit_amount))


def build_budget_url(budget: Budget) -> str:
    return f"{BUDGETS_URL}/{budget.id}"


def read_budget_items(send_json: JsonSender, month: str = "2026-11") -> list[dict[str, object]]:
    return send_json("GET", f"{BUDGETS_URL}?month={month}").json()["items"]


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget(send_json: JsonSender, groceries: Category) -> None:
    response = send_json("POST", BUDGETS_URL, {"category_id": groceries.id, "month": "2026-11", "limit_amount": "20000"})
    budget = Budget.objects.get()

    expected_body = {
        "id": budget.id,
        "category_id": groceries.id,
        "month": "2026-11",
        "limit_amount": "20000.00",
        "spent_amount": "0.00",
        "remaining_amount": "20000.00",
        "is_exceeded": False,
    }

    assert response.status_code == HTTPStatus.CREATED
    assert response.json() == expected_body
    assert budget.month == NOVEMBER


@pytest.mark.usefixtures("signed_in_user")
def test_spent_counts_only_the_month_category_and_owner(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    foreign_account: Account,
    groceries: Category,
    cafe: Category,
) -> None:
    cash_account = make_account(user, name="Наличные", kind="cash")
    make_budget(user, groceries)

    # Первый и последний день месяца входят в бюджет, соседние месяцы и чужие расходы в той же общей категории нет
    make_operation(card_account, groceries, "100.00", operation_date=date(2026, 11, 1))
    make_operation(cash_account, groceries, "250.50", operation_date=date(2026, 11, 30))
    make_operation(card_account, groceries, "999.00", operation_date=date(2026, 10, 31))
    make_operation(card_account, groceries, "999.00", operation_date=date(2026, 12, 1))
    make_operation(card_account, cafe, "999.00", operation_date=date(2026, 11, 15))
    make_operation(foreign_account, groceries, "999.00", operation_date=date(2026, 11, 15))
    make_transfer(card_account, cash_account, "999.00", operation_date=date(2026, 11, 15))
    items = read_budget_items(send_json)

    assert [(item["spent_amount"], item["remaining_amount"]) for item in items] == [("350.50", "649.50")]


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("spent", "expected_remaining", "expected_exceeded"),
    [("999.99", "0.01", False), ("1000.00", "0.00", False), ("1250.50", "-250.50", True)],
    ids=["under-limit", "at-limit", "over-limit"],
)
def test_exceeded_budget(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    groceries: Category,
    spent: str,
    expected_remaining: str,
    expected_exceeded: bool,
) -> None:
    make_budget(user, groceries)
    make_operation(card_account, groceries, spent, operation_date=date(2026, 11, 18))
    item = read_budget_items(send_json)[0]

    assert item["spent_amount"] == spent
    assert item["remaining_amount"] == expected_remaining
    assert item["is_exceeded"] is expected_exceeded


@pytest.mark.usefixtures("signed_in_user")
def test_list_budgets_returns_one_month_in_id_order(send_json: JsonSender, user: User, groceries: Category, cafe: Category) -> None:
    first = make_budget(user, cafe)
    second = make_budget(user, groceries)
    make_budget(user, groceries, month=DECEMBER)
    response = send_json("GET", f"{BUDGETS_URL}?month=2026-11")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["month"] == "2026-11"
    assert [item["id"] for item in response.json()["items"]] == [first.id, second.id]


@pytest.mark.usefixtures("signed_in_user", "month_edge_now")
def test_list_budgets_defaults_to_users_month(send_json: JsonSender, user: User, groceries: Category) -> None:
    december_budget = make_budget(user, groceries, month=DECEMBER)
    make_budget(user, groceries, month=NOVEMBER)
    response = send_json("GET", BUDGETS_URL)

    assert response.json()["month"] == "2026-12"
    assert [item["id"] for item in response.json()["items"]] == [december_budget.id]


@pytest.mark.usefixtures("signed_in_user")
def test_list_budgets_hides_foreign_budgets(send_json: JsonSender, other_user: User, groceries: Category) -> None:
    make_budget(other_user, groceries)

    assert read_budget_items(send_json) == []


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("month", ["2026-13", "2026-00", "11.2026", "2026-1"])
def test_list_budgets_rejects_bad_month(send_json: JsonSender, month: str) -> None:
    response = send_json("GET", f"{BUDGETS_URL}?month={month}")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert response.json()["detail"][0]["loc"] == ["query", "month"]
    assert read_messages(response) == {"month": "Месяц записывается строкой вида 2026-11"}


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("month", ["0000-01", "1899-12", "3000-01", "9999-12"])
def test_list_budgets_rejects_month_outside_years(send_json: JsonSender, month: str) -> None:
    # Декабрь 9999 года раньше доходил до расчёта следующего месяца и давал 500
    response = send_json("GET", f"{BUDGETS_URL}?month={month}")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"month": "Год должен быть от 1900 до 2999"}


@pytest.mark.usefixtures("signed_in_user")
def test_budget_at_the_last_supported_month(send_json: JsonSender, groceries: Category) -> None:
    response = send_json("POST", BUDGETS_URL, {"category_id": groceries.id, "month": "2999-12", "limit_amount": "500.00"})

    assert response.status_code == HTTPStatus.CREATED
    assert read_budget_items(send_json, month="2999-12")[0]["month"] == "2999-12"


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget_counts_existing_expenses(send_json: JsonSender, card_account: Account, groceries: Category) -> None:
    make_operation(card_account, groceries, "1500.00", operation_date=date(2026, 11, 18))
    response = send_json("POST", BUDGETS_URL, {"category_id": groceries.id, "month": "2026-11", "limit_amount": "1000.00"})

    assert response.status_code == HTTPStatus.CREATED
    assert response.json()["spent_amount"] == "1500.00"
    assert response.json()["is_exceeded"] is True


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget_accepts_own_expense_category(send_json: JsonSender, user: User) -> None:
    hobby = Category.objects.create(user=user, name="Хобби", kind="expense")
    response = send_json("POST", BUDGETS_URL, {"category_id": hobby.id, "month": "2026-11", "limit_amount": "500"})

    assert response.status_code == HTTPStatus.CREATED


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget_rejects_second_budget_of_category(send_json: JsonSender, user: User, groceries: Category) -> None:
    make_budget(user, groceries)
    response = send_json("POST", BUDGETS_URL, {"category_id": groceries.id, "month": "2026-11", "limit_amount": "500"})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"category_id": "На эту категорию бюджет месяца уже есть"}
    assert Budget.objects.count() == 1


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget_rejects_income_category(send_json: JsonSender, salary: Category) -> None:
    response = send_json("POST", BUDGETS_URL, {"category_id": salary.id, "month": "2026-11", "limit_amount": "500"})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"category_id": "Бюджет заводится только по категории расходов"}


@pytest.mark.usefixtures("signed_in_user")
def test_create_budget_rejects_foreign_and_missing_categories(send_json: JsonSender, other_user: User, groceries: Category) -> None:
    fishing = Category.objects.create(user=other_user, name="Рыбалка", kind="expense")

    for category_id in (fishing.id, groceries.id + 1000):
        response = send_json("POST", BUDGETS_URL, {"category_id": category_id, "month": "2026-11", "limit_amount": "500"})

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"category_id": "Категория не найдена"}

    assert not Budget.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [
        ({"month": "2026-13"}, ("month", "planner_format")),
        ({"month": "2026-11-01"}, ("month", "planner_format")),
        ({"month": 202611}, ("month", "planner_format")),
        ({"month": "9999-12"}, ("month", "planner_format")),
        ({"limit_amount": "0"}, ("limit_amount", "greater_than")),
        ({"limit_amount": 500}, ("limit_amount", "planner_format")),
        ({"category_id": "4"}, ("category_id", "int_type")),
        ({"user_id": 1}, ("user_id", "extra_forbidden")),
    ],
    ids=["month-13", "month-with-day", "month-number", "month-9999", "limit-zero", "limit-number", "category-string", "extra-field"],
)
def test_create_budget_rejects_invalid_input(
    send_json: JsonSender,
    groceries: Category,
    changes: dict[str, object],
    expected_error: tuple[str, str],
) -> None:
    body = {"category_id": groceries.id, "month": "2026-11", "limit_amount": "500"} | changes
    response = send_json("POST", BUDGETS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]
    assert not Budget.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
def test_update_budget_limit(send_json: JsonSender, user: User, card_account: Account, groceries: Category) -> None:
    budget = make_budget(user, groceries)
    make_operation(card_account, groceries, "800.00", operation_date=date(2026, 11, 5))
    response = send_json("PATCH", build_budget_url(budget), {"limit_amount": "750"})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["limit_amount"] == "750.00"
    assert response.json()["remaining_amount"] == "-50.00"
    assert response.json()["is_exceeded"] is True


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("field_name", ["month", "category_id"])
def test_update_budget_keeps_month_and_category(send_json: JsonSender, user: User, groceries: Category, field_name: str) -> None:
    budget = make_budget(user, groceries)
    new_values = {"month": "2026-12", "category_id": groceries.id}
    response = send_json("PATCH", build_budget_url(budget), {field_name: new_values[field_name]})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [(field_name, "extra_forbidden")]


@pytest.mark.usefixtures("signed_in_user")
def test_update_budget_rejects_null_limit(send_json: JsonSender, user: User, groceries: Category) -> None:
    budget = make_budget(user, groceries)
    response = send_json("PATCH", build_budget_url(budget), {"limit_amount": None})
    budget.refresh_from_db()

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [("limit_amount", "planner_format")]
    assert budget.limit_amount == Decimal("1000.00")


@pytest.mark.usefixtures("signed_in_user")
def test_update_budget_with_empty_body_changes_nothing(send_json: JsonSender, user: User, groceries: Category) -> None:
    budget = make_budget(user, groceries)
    response = send_json("PATCH", build_budget_url(budget), {})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["limit_amount"] == "1000.00"


@pytest.mark.usefixtures("signed_in_user")
def test_delete_budget(send_json: JsonSender, user: User, groceries: Category) -> None:
    budget = make_budget(user, groceries)
    response = send_json("DELETE", build_budget_url(budget))

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Budget.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_foreign_budget_is_not_found(send_json: JsonSender, other_user: User, groceries: Category, method: str) -> None:
    foreign_budget = make_budget(other_user, groceries)
    body = {"limit_amount": "1.00"} if method == "PATCH" else None
    response = send_json(method, build_budget_url(foreign_budget), body)
    foreign_budget.refresh_from_db()

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert foreign_budget.limit_amount == Decimal("1000.00")


@pytest.mark.usefixtures("signed_in_user")
def test_copy_budgets_skips_taken_categories(
    send_json: JsonSender,
    user: User,
    other_user: User,
    card_account: Account,
    groceries: Category,
    cafe: Category,
) -> None:
    transport = Category.objects.get(user=None, kind="expense", name="Транспорт")
    make_budget(user, groceries, month=NOVEMBER, limit_amount="20000.00")
    make_budget(user, cafe, month=NOVEMBER, limit_amount="3000.00")
    make_budget(other_user, transport, month=NOVEMBER)
    taken_budget = make_budget(user, cafe, month=DECEMBER, limit_amount="2500.00")
    make_operation(card_account, groceries, "50.00", operation_date=date(2026, 11, 20))
    response = send_json("POST", COPY_URL, {"source_month": "2026-11", "target_month": "2026-12"})
    copied = Budget.objects.get(month=DECEMBER, category=groceries)
    taken_budget.refresh_from_db()

    expected_items = [
        {
            "id": copied.id,
            "category_id": groceries.id,
            "month": "2026-12",
            "limit_amount": "20000.00",
            "spent_amount": "0.00",
            "remaining_amount": "20000.00",
            "is_exceeded": False,
        },
    ]

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": expected_items}
    assert taken_budget.limit_amount == Decimal("2500.00")
    assert not Budget.objects.filter(user=user, category=transport).exists()


@pytest.mark.usefixtures("signed_in_user")
def test_copy_budgets_rejects_same_month(send_json: JsonSender) -> None:
    response = send_json("POST", COPY_URL, {"source_month": "2026-11", "target_month": "2026-11"})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"target_month": "Месяц назначения совпадает с исходным"}


@pytest.mark.usefixtures("signed_in_user")
def test_copy_budgets_rejects_month_outside_years(send_json: JsonSender, user: User, groceries: Category) -> None:
    # Раньше бюджет записывался, а ответ падал на расчёте следующего месяца с кодом 500
    make_budget(user, groceries)
    response = send_json("POST", COPY_URL, {"source_month": "2026-11", "target_month": "9999-12"})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"target_month": "Год должен быть от 1900 до 2999"}
    assert Budget.objects.count() == 1


def test_copy_skips_a_budget_taken_meanwhile(monkeypatch: pytest.MonkeyPatch, user: User, groceries: Category) -> None:
    # Ту же категорию в другой вкладке заняли между отбором и записью: перенос пропускает её без ошибки
    make_budget(user, groceries)
    duplicate_error = IntegrityError("duplicate key")
    monkeypatch.setattr(Budget.objects, "create", mock.Mock(side_effect=duplicate_error))
    monkeypatch.setattr(services, "is_budget_taken", mock.Mock(return_value=True))

    assert services.copy_budgets(user, NOVEMBER, DECEMBER) == []


def test_copy_raises_an_unexpected_integrity_error(monkeypatch: pytest.MonkeyPatch, user: User, groceries: Category) -> None:
    make_budget(user, groceries)
    unexpected_error = IntegrityError("check violation")
    monkeypatch.setattr(Budget.objects, "create", mock.Mock(side_effect=unexpected_error))

    with pytest.raises(IntegrityError):
        services.copy_budgets(user, NOVEMBER, DECEMBER)


@pytest.mark.usefixtures("signed_in_user")
def test_copy_budgets_without_source_creates_nothing(send_json: JsonSender) -> None:
    response = send_json("POST", COPY_URL, {"source_month": "2026-10", "target_month": "2026-11"})

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": []}


@pytest.mark.usefixtures("signed_in_user")
def test_deleting_own_category_removes_its_budgets(send_json: JsonSender, user: User) -> None:
    hobby = Category.objects.create(user=user, name="Хобби", kind="expense")
    make_budget(user, hobby)
    response = send_json("DELETE", f"/api/categories/{hobby.id}")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Budget.objects.exists()
