from datetime import date
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
import pytest

from ledger.models import Account, Category, Operation, RecurringRule
from ledger.tests.factories import make_account
from recurring import services
from recurring.services import apply_due_rules, describe_rule
from recurring.tests.factories import at_noon, frozen_at, make_rule, read_planned_dates
from users.models import User

pytestmark = pytest.mark.django_db

NOVEMBER_21 = date(2026, 11, 21)


@pytest.fixture
def housing(db: None) -> Category:
    return Category.objects.get(user=None, kind="expense", name="Жильё")


def test_double_run_after_downtime_creates_each_date_once(card_account: Account, housing: Category) -> None:
    # Сервер простоял три месяца: первый запуск догоняет пропущенные даты, второй ничего не добавляет
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 9, 5))

    with frozen_at(at_noon(NOVEMBER_21)):
        first_run = apply_due_rules()
        second_run = apply_due_rules()

    rule.refresh_from_db()

    assert read_planned_dates(rule) == [date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5)]
    assert first_run.operation_count == 3
    assert second_run.operation_count == 0
    assert rule.next_date == date(2026, 12, 5)


def test_rule_operation_copies_the_rule(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, name="Аренда квартиры", next_date=date(2026, 11, 5))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()

    operation = Operation.objects.get(recurring_rule=rule)
    operation_values = (operation.kind, operation.amount, operation.date, operation.planned_date, operation.note, operation.account_id)

    assert operation_values == ("expense", Decimal("35000.00"), date(2026, 11, 5), date(2026, 11, 5), "Аренда квартиры", card_account.id)
    assert operation.user_id == card_account.user_id


def test_income_rule_creates_income(card_account: Account, salary: Category) -> None:
    rule = make_rule(card_account, salary, name="Зарплата", day=10, next_date=date(2026, 11, 10))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()

    assert Operation.objects.get(recurring_rule=rule).kind == "income"


def test_rule_on_31st_follows_month_ends_and_leap_day(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=31, start_date=date(2027, 12, 1), next_date=date(2027, 12, 31))

    with frozen_at(at_noon(date(2028, 3, 1))):
        apply_due_rules()

    rule.refresh_from_db()

    assert read_planned_dates(rule) == [date(2027, 12, 31), date(2028, 1, 31), date(2028, 2, 29)]
    assert rule.next_date == date(2028, 3, 31)


def test_rule_stops_after_its_end_date(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 9, 5), end_date=date(2026, 10, 20))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()

    rule.refresh_from_db()

    assert read_planned_dates(rule) == [date(2026, 9, 5), date(2026, 10, 5)]
    assert rule.next_date == date(2026, 11, 5)
    assert describe_rule(rule)["next_date"] is None


def test_deleted_operation_is_not_created_again(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, next_date=date(2026, 11, 5))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()
        Operation.objects.filter(recurring_rule=rule).delete()
        apply_due_rules()

    assert read_planned_dates(rule) == []


def test_failure_of_one_rule_does_not_stop_others(
    monkeypatch: pytest.MonkeyPatch,
    card_account: Account,
    housing: Category,
    salary: Category,
) -> None:
    broken_rule = make_rule(card_account, housing, next_date=date(2026, 11, 5))
    healthy_rule = make_rule(card_account, salary, name="Зарплата", next_date=date(2026, 11, 5))
    create_operation = services.create_rule_operation

    def fail_for_broken_rule(rule: RecurringRule, planned_date: date) -> bool:
        if rule.id == broken_rule.id:
            raise RuntimeError("сбой записи операции")

        return create_operation(rule, planned_date)

    monkeypatch.setattr(services, "create_rule_operation", fail_for_broken_rule)

    with frozen_at(at_noon(NOVEMBER_21)):
        result = apply_due_rules()

    broken_rule.refresh_from_db()

    assert (result.rule_count, result.operation_count, result.failed_count) == (2, 1, 1)
    assert broken_rule.next_date == date(2026, 11, 5)
    assert read_planned_dates(broken_rule) == []
    assert read_planned_dates(healthy_rule) == [date(2026, 11, 5)]


def test_inactive_rule_is_not_applied(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, next_date=date(2026, 11, 5), is_active=False)

    with frozen_at(at_noon(NOVEMBER_21)):
        result = apply_due_rules()

    rule.refresh_from_db()

    assert result.rule_count == 0
    assert read_planned_dates(rule) == []
    assert rule.next_date == date(2026, 11, 5)


@pytest.mark.usefixtures("frozen_now")
def test_rule_waits_for_its_owners_today(card_account: Account, housing: Category, other_user: User) -> None:
    # В этот момент в Екатеринбурге уже 21 ноября, а у владельца с поясом UTC ещё 20-е
    utc_account = make_account(other_user, name="Карта в UTC")
    yekaterinburg_rule = make_rule(card_account, housing, day=21, next_date=NOVEMBER_21)
    utc_rule = make_rule(utc_account, housing, day=21, next_date=NOVEMBER_21)
    apply_due_rules()

    assert read_planned_dates(yekaterinburg_rule) == [NOVEMBER_21]
    assert read_planned_dates(utc_rule) == []


def test_apply_command_reports_the_run(card_account: Account, housing: Category) -> None:
    make_rule(card_account, housing, next_date=date(2026, 11, 5))
    output = StringIO()

    with frozen_at(at_noon(NOVEMBER_21)):
        call_command("apply_recurring_rules", stdout=output)

    assert "Правил к применению: 1, создано операций: 1, с ошибкой: 0" in output.getvalue()
