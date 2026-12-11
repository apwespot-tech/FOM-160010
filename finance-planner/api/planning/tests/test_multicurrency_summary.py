from datetime import date
from decimal import Decimal

import pytest

from currencies.models import ExchangeRate
from currencies.tests.factories import make_rate
from finance_planner.testing import JsonSender
from ledger.models import Account, Category, Operation, Transfer
from ledger.tests.factories import make_account, make_operation, make_transfer
from planning.models import Budget
from users.models import User

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("signed_in_user")]

SUMMARY_URL = "/api/summary?date_from=2026-11-01&date_to=2026-11-30"
BUDGETS_URL = "/api/budgets?month=2026-11"
NOVEMBER_15 = date(2026, 11, 15)


@pytest.fixture
def dollar_rate(db: None) -> ExchangeRate:
    return make_rate("USD", date(2026, 11, 14), "81.0000")


@pytest.fixture
def dollar_account(user: User) -> Account:
    return Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD", initial_balance=Decimal("100.00"))


def make_dollar_operation(account: Account, category: Category, amount: str, rate: ExchangeRate) -> Operation:
    return Operation.objects.create(
        user=account.user,
        account=account,
        category=category,
        kind=category.kind,
        amount=Decimal(amount),
        date=NOVEMBER_15,
        exchange_rate=rate,
    )


def test_summary_counts_foreign_operations_in_roubles(
    send_json: JsonSender,
    card_account: Account,
    dollar_account: Account,
    dollar_rate: ExchangeRate,
    groceries: Category,
    salary: Category,
) -> None:
    make_operation(card_account, groceries, "1000.00", operation_date=NOVEMBER_15)
    make_dollar_operation(dollar_account, groceries, "12.35", dollar_rate)
    make_dollar_operation(dollar_account, salary, "100.00", dollar_rate)
    body = send_json("GET", SUMMARY_URL).json()

    # 12.35 доллара по 81 рублю дают 1000.35 рубля. Остаток долларового счёта 187.65 доллара даёт 15 199.65 рубля
    assert body["expense_total"] == "2000.35"
    assert body["income_total"] == "8100.00"
    assert body["expenses_by_category"] == [{"category_id": groceries.id, "amount": "2000.35"}]
    assert body["total_balance"] == "15199.65"


def test_total_balance_matches_the_accounts_page(
    send_json: JsonSender,
    card_account: Account,
    dollar_account: Account,
    dollar_rate: ExchangeRate,
    groceries: Category,
) -> None:
    make_dollar_operation(dollar_account, groceries, "0.33", dollar_rate)
    summary_total = send_json("GET", SUMMARY_URL).json()["total_balance"]
    accounts_total = send_json("GET", "/api/accounts").json()["total_balance"]

    assert summary_total == accounts_total


def test_exchange_difference_is_shown_apart_from_expenses(send_json: JsonSender, user: User, card_account: Account) -> None:
    savings_account = make_account(user, name="Копилка", kind="savings")
    november_loss = make_transfer(card_account, savings_account, "100.00", operation_date=NOVEMBER_15)
    november_gain = make_transfer(card_account, savings_account, "100.00", operation_date=date(2026, 11, 30))
    october_loss = make_transfer(card_account, savings_account, "100.00", operation_date=date(2026, 10, 31))
    Transfer.objects.filter(id=november_loss.id).update(exchange_difference=Decimal("250.00"))
    Transfer.objects.filter(id=november_gain.id).update(exchange_difference=Decimal("-40.00"))
    Transfer.objects.filter(id=october_loss.id).update(exchange_difference=Decimal("999.00"))
    body = send_json("GET", SUMMARY_URL).json()

    assert body["exchange_difference"] == "210.00"
    assert body["expense_total"] == "0.00"


def test_budget_counts_foreign_expenses_in_roubles(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    dollar_account: Account,
    dollar_rate: ExchangeRate,
    groceries: Category,
) -> None:
    Budget.objects.create(user=user, category=groceries, month=date(2026, 11, 1), limit_amount=Decimal("1500.00"))
    make_operation(card_account, groceries, "1000.00", operation_date=NOVEMBER_15)
    make_dollar_operation(dollar_account, groceries, "12.35", dollar_rate)
    budget = send_json("GET", BUDGETS_URL).json()["items"][0]

    assert budget["spent_amount"] == "2000.35"
    assert budget["remaining_amount"] == "-500.35"
    assert budget["is_exceeded"] is True


def test_half_kopeck_rounds_away_from_zero_everywhere(send_json: JsonSender, user: User, groceries: Category) -> None:
    # 0.10 доллара по 0.0500 дают ровно половину копейки. PostgreSQL в сводке и бюджете и Python в списке операций округляют
    # её одинаково, от нуля, поэтому все суммы сходятся, а отрицательный остаток даёт минус копейку
    tiny_rate = make_rate("USD", NOVEMBER_15, "0.0500")
    cents_account = Account.objects.create(user=user, name="Центы", kind="cash", currency="USD")
    make_dollar_operation(cents_account, groceries, "0.10", tiny_rate)
    Budget.objects.create(user=user, category=groceries, month=date(2026, 11, 1), limit_amount=Decimal("1.00"))
    summary = send_json("GET", SUMMARY_URL).json()
    operation = send_json("GET", "/api/operations").json()["items"][0]
    budget = send_json("GET", BUDGETS_URL).json()["items"][0]
    account = send_json("GET", "/api/accounts").json()["items"][0]

    assert operation["amount_rub"] == "0.01"
    assert summary["expense_total"] == "0.01"
    assert summary["expenses_by_category"] == [{"category_id": groceries.id, "amount": "0.01"}]
    assert budget["spent_amount"] == "0.01"
    assert account["balance"] == "-0.10"
    assert account["balance_rub"] == "-0.01"
