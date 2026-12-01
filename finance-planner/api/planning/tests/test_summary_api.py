from collections.abc import Iterator
from datetime import date, datetime, UTC
from decimal import Decimal
from http import HTTPStatus
from unittest import mock

import pytest

from finance_planner.testing import JsonSender
from ledger.models import Account, Category
from ledger.tests.factories import make_account, make_operation, make_transfer, read_messages
from planning.models import Budget, Goal
from users.models import User

pytestmark = pytest.mark.django_db

SUMMARY_URL = "/api/summary"
NOVEMBER_PERIOD = "?date_from=2026-11-01&date_to=2026-11-30"
# В Екатеринбурге в этот момент уже 1 декабря, а в UTC ещё 30 ноября
MONTH_EDGE_NOW = datetime(2026, 11, 30, 20, 30, tzinfo=UTC)


@pytest.fixture
def month_edge_now() -> Iterator[datetime]:
    with mock.patch("django.utils.timezone.now", return_value=MONTH_EDGE_NOW):
        yield MONTH_EDGE_NOW


@pytest.fixture
def cafe(db: None) -> Category:
    return Category.objects.get(user=None, kind="expense", name="Кафе")


@pytest.mark.usefixtures("signed_in_user")
def test_summary_counts_the_period_with_its_boundaries(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    foreign_account: Account,
    groceries: Category,
    cafe: Category,
    salary: Category,
) -> None:
    savings_account = make_account(user, name="Копилка", kind="savings")
    make_operation(card_account, salary, "50000.00", operation_date=date(2026, 11, 1))
    make_operation(card_account, groceries, "1200.00", operation_date=date(2026, 11, 1))
    make_operation(card_account, cafe, "800.00", operation_date=date(2026, 11, 30))
    make_operation(card_account, groceries, "300.50", operation_date=date(2026, 11, 15))
    make_operation(card_account, groceries, "999.00", operation_date=date(2026, 10, 31))
    make_operation(card_account, cafe, "999.00", operation_date=date(2026, 12, 1))
    make_operation(foreign_account, groceries, "999.00", operation_date=date(2026, 11, 15))
    make_transfer(card_account, savings_account, "5000.00", operation_date=date(2026, 11, 10))
    body = send_json("GET", f"{SUMMARY_URL}{NOVEMBER_PERIOD}").json()
    category_sum = sum((Decimal(item["amount"]) for item in body["expenses_by_category"]), Decimal("0"))

    expected_categories = [
        {"category_id": groceries.id, "amount": "1500.50"},
        {"category_id": cafe.id, "amount": "800.00"},
    ]

    assert body["date_from"] == "2026-11-01"
    assert body["date_to"] == "2026-11-30"
    assert body["income_total"] == "50000.00"
    assert body["expense_total"] == "2300.50"
    assert body["expenses_by_category"] == expected_categories
    assert category_sum == Decimal(body["expense_total"])


@pytest.mark.usefixtures("signed_in_user")
def test_total_balance_counts_every_account_and_operation(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    groceries: Category,
    salary: Category,
) -> None:
    archived_account = make_account(user, name="Старая карта", initial_balance="250.00", is_archived=True)
    make_operation(card_account, salary, "3000.00", operation_date=date(2026, 9, 5))
    make_operation(card_account, groceries, "400.00", operation_date=date(2026, 11, 5))
    make_transfer(card_account, archived_account, "100.00", operation_date=date(2026, 11, 6))
    body = send_json("GET", f"{SUMMARY_URL}{NOVEMBER_PERIOD}").json()
    accounts_total = send_json("GET", "/api/accounts").json()["total_balance"]

    assert body["total_balance"] == "3850.00"
    assert body["total_balance"] == accounts_total


@pytest.mark.usefixtures("signed_in_user")
def test_empty_period(send_json: JsonSender, card_account: Account, groceries: Category) -> None:
    make_operation(card_account, groceries, "100.00", operation_date=date(2026, 10, 5))
    body = send_json("GET", f"{SUMMARY_URL}{NOVEMBER_PERIOD}").json()

    assert body["income_total"] == "0.00"
    assert body["expense_total"] == "0.00"
    assert body["expenses_by_category"] == []
    assert body["budgets"] == []
    assert body["goals"] == []
    assert body["total_balance"] == "900.00"


@pytest.mark.usefixtures("signed_in_user", "month_edge_now")
def test_summary_defaults_to_users_current_month(send_json: JsonSender, card_account: Account, groceries: Category) -> None:
    make_operation(card_account, groceries, "70.00", operation_date=date(2026, 12, 1))
    make_operation(card_account, groceries, "30.00", operation_date=date(2026, 11, 30))
    body = send_json("GET", SUMMARY_URL).json()

    assert body["date_from"] == "2026-12-01"
    assert body["date_to"] == "2026-12-31"
    assert body["expense_total"] == "70.00"


@pytest.mark.usefixtures("signed_in_user")
def test_summary_shows_budgets_of_the_last_month_and_all_goals(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    groceries: Category,
) -> None:
    october_budget = Budget.objects.create(user=user, category=groceries, month=date(2026, 10, 1), limit_amount=Decimal("500.00"))
    november_budget = Budget.objects.create(user=user, category=groceries, month=date(2026, 11, 1), limit_amount=Decimal("100.00"))
    goal = Goal.objects.create(user=user, name="Отпуск", target_amount=Decimal("1000.00"), deadline=date(2027, 6, 1))
    make_operation(card_account, groceries, "150.00", operation_date=date(2026, 11, 3))
    body = send_json("GET", f"{SUMMARY_URL}?date_from=2026-10-15&date_to=2026-11-10").json()

    assert [budget["id"] for budget in body["budgets"]] == [november_budget.id]
    assert body["budgets"][0]["is_exceeded"] is True
    assert october_budget.id not in [budget["id"] for budget in body["budgets"]]
    assert [item["id"] for item in body["goals"]] == [goal.id]


@pytest.mark.usefixtures("signed_in_user")
def test_summary_hides_other_users_data(send_json: JsonSender, other_user: User, foreign_account: Account, groceries: Category) -> None:
    make_operation(foreign_account, groceries, "500.00", operation_date=date(2026, 11, 5))
    Budget.objects.create(user=other_user, category=groceries, month=date(2026, 11, 1), limit_amount=Decimal("100.00"))
    Goal.objects.create(user=other_user, name="Чужая цель", target_amount=Decimal("1000.00"), deadline=date(2027, 6, 1))
    body = send_json("GET", f"{SUMMARY_URL}{NOVEMBER_PERIOD}").json()

    assert body["total_balance"] == "0.00"
    assert body["expense_total"] == "0.00"
    assert body["budgets"] == []
    assert body["goals"] == []


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("query", "expected_messages"),
    [
        ("?date_from=2026-11-01", {"date_to": "Начало и конец периода передаются вместе"}),
        ("?date_to=2026-11-30", {"date_from": "Начало и конец периода передаются вместе"}),
        ("?date_from=2026-11-30&date_to=2026-11-01", {"date_to": "Начало периода позже конца"}),
        ("?date_from=01.11.2026&date_to=2026-11-30", {"date_from": "Дата записывается строкой вида 2026-11-18"}),
    ],
    ids=["no-end", "no-start", "reversed", "date-format"],
)
def test_summary_rejects_bad_period(send_json: JsonSender, query: str, expected_messages: dict[str, str]) -> None:
    response = send_json("GET", f"{SUMMARY_URL}{query}")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert response.json()["code"] == "validation_error"
    assert response.json()["detail"][0]["loc"][0] == "query"
    assert read_messages(response) == expected_messages
