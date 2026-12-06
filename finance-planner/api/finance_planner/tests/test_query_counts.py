from collections.abc import Callable
from datetime import date
from decimal import Decimal
from http import HTTPStatus

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
import pytest

from currencies.models import ExchangeRate
from ledger.models import Account, Category, Operation, RecurringRule
from ledger.tests.factories import DEFAULT_OPERATION_DATE, make_account, make_operation, make_transfer
from planning.models import Budget, Goal
from users.models import User

pytestmark = pytest.mark.django_db

FIRST_BATCH = range(1)
SECOND_BATCH = range(1, 20)
TOTAL_RECORD_COUNT = len(FIRST_BATCH) + len(SECOND_BATCH)
NOVEMBER = date(2026, 11, 1)
GOAL_DEADLINE = date(2027, 6, 1)
RULE_START = date(2026, 12, 1)
RATE_CURRENCIES = "AUD BYN CAD CHF CNY CZK DKK EUR GBP HKD INR JPY KZT NOK PLN SEK SGD TRY USD ZAR".split()
DOLLAR_RATE_DATE = date(2026, 11, 14)

RecordSeeder = Callable[[User, range], None]
RowCounter = Callable[[dict[str, object]], int]


def find_groceries() -> Category:
    return Category.objects.get(user=None, kind="expense", name="Продукты")


def make_own_expense_category(user: User, number: int) -> Category:
    return Category.objects.create(user=user, name=f"Расход {number}", kind="expense")


def find_dollar_rate() -> ExchangeRate:
    rate_values = {"nominal": 1, "value": Decimal("81.0000")}
    rate, _ = ExchangeRate.objects.get_or_create(currency="USD", date=DOLLAR_RATE_DATE, defaults=rate_values)

    return rate


def make_dollar_account(user: User, name: str) -> Account:
    return Account.objects.create(user=user, name=name, kind="cash", currency="USD", initial_balance=Decimal("100.00"))


def make_dollar_operation(account: Account, category: Category) -> Operation:
    return Operation.objects.create(
        user=account.user,
        account=account,
        category=category,
        kind=category.kind,
        amount=Decimal("10.00"),
        date=DEFAULT_OPERATION_DATE,
        exchange_rate=find_dollar_rate(),
    )


def is_dollar_record(number: int) -> bool:
    # Чётные записи в долларах: так валютная ветка есть уже в первой партии, и курс нужен с первого запроса
    return number % 2 == 0


def seed_accounts(user: User, numbers: range) -> None:
    groceries = find_groceries()

    for number in numbers:
        if is_dollar_record(number):
            account = make_dollar_account(user, f"Доллары {number}")
            make_dollar_operation(account, groceries)
        else:
            account = make_account(user, name=f"Счёт {number}", initial_balance="1000.00")
            make_operation(account, groceries)


def seed_operations(user: User, numbers: range) -> None:
    rouble_account = user.accounts.filter(currency="RUB").first() or make_account(user)
    dollar_account = user.accounts.filter(currency="USD").first() or make_dollar_account(user, "Доллары")
    groceries = find_groceries()

    for number in numbers:
        if is_dollar_record(number):
            make_dollar_operation(dollar_account, groceries)
        else:
            make_operation(rouble_account, groceries)


def seed_transfers(user: User, numbers: range) -> None:
    for number in numbers:
        from_account = make_account(user, name=f"Откуда {number}")
        to_account = make_account(user, name=f"Куда {number}")
        make_transfer(from_account, to_account, "100.00")


def seed_budgets(user: User, numbers: range) -> None:
    account = user.accounts.filter(currency="RUB").first() or make_account(user)

    for number in numbers:
        category = make_own_expense_category(user, number)
        Budget.objects.create(user=user, category=category, month=NOVEMBER, limit_amount=Decimal("500.00"))
        make_operation(account, category)


def seed_goals(user: User, numbers: range) -> None:
    for number in numbers:
        account = make_account(user, name=f"Копилка {number}", kind="savings", initial_balance="300.00")
        Goal.objects.create(user=user, name=f"Цель {number}", target_amount=Decimal("1000.00"), deadline=GOAL_DEADLINE, account=account)


def seed_rules(user: User, numbers: range) -> None:
    account = user.accounts.filter(currency="RUB").first() or make_account(user)
    groceries = find_groceries()

    for number in numbers:
        RecurringRule.objects.create(
            user=user,
            name=f"Правило {number}",
            account=account,
            category=groceries,
            amount=Decimal("100.00"),
            frequency="monthly",
            day=1,
            start_date=RULE_START,
            next_date=RULE_START,
        )


def seed_rates(user: User, numbers: range) -> None:
    for number in numbers:
        ExchangeRate.objects.create(currency=RATE_CURRENCIES[number], date=NOVEMBER, nominal=1, value=Decimal("10.0000"))


def seed_summary(user: User, numbers: range) -> None:
    # Общий баланс сводки пересчитывает остатки долларовых счетов, а итоги складывают рублёвые эквиваленты операций
    seed_accounts(user, numbers)
    seed_budgets(user, numbers)
    seed_goals(user, numbers)


def count_items(body: dict[str, object]) -> int:
    return len(body["items"])


def count_summary_budgets(body: dict[str, object]) -> int:
    return len(body["budgets"])


def count_queries(client: Client, path: str) -> int:
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path)

    assert response.status_code == HTTPStatus.OK

    return len(captured.captured_queries)


# Список из одной записи и из двадцати делает одинаковое число запросов: запрос на каждую строку (N+1) этот тест бы поймал
@pytest.mark.parametrize(
    ("path", "seed_records", "count_rows"),
    [
        ("/api/accounts", seed_accounts, count_items),
        ("/api/operations", seed_operations, count_items),
        ("/api/transfers", seed_transfers, count_items),
        ("/api/budgets?month=2026-11", seed_budgets, count_items),
        ("/api/goals", seed_goals, count_items),
        ("/api/recurring-rules", seed_rules, count_items),
        ("/api/summary?date_from=2026-11-01&date_to=2026-11-30", seed_summary, count_summary_budgets),
        ("/api/exchange-rates", seed_rates, count_items),
    ],
    ids=["accounts", "operations", "transfers", "budgets", "goals", "rules", "summary", "exchange-rates"],
)
def test_list_query_count_does_not_grow_with_rows(
    csrf_client: Client,
    user: User,
    django_assert_num_queries: Callable[..., object],
    path: str,
    seed_records: RecordSeeder,
    count_rows: RowCounter,
) -> None:
    csrf_client.force_login(user)
    seed_records(user, FIRST_BATCH)
    # Первый запрос прогревает сессию, а считаются запросы второго
    csrf_client.get(path)
    single_row_query_count = count_queries(csrf_client, path)
    seed_records(user, SECOND_BATCH)

    with django_assert_num_queries(single_row_query_count):
        response = csrf_client.get(path)

    assert count_rows(response.json()) == TOTAL_RECORD_COUNT
