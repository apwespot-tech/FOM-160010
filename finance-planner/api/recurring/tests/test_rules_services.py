from datetime import date, datetime, UTC
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.db import IntegrityError
import pytest

from currencies import cbr_client
from currencies.models import DailyRatesCheck
from currencies.services import load_missing_rates
from currencies.tests.factories import answer_like_the_bank, make_rate
from ledger.models import Account, Category, Operation, RecurringRule
from ledger.tests.factories import make_account
from recurring import services
from recurring.services import apply_due_rules, describe_rule
from recurring.tests.factories import at_noon, frozen_at, make_rule, read_planned_dates
from users.models import User

pytestmark = pytest.mark.django_db

NOVEMBER_21 = date(2026, 11, 21)
SATURDAY = date(2026, 12, 5)
# 16:00 пятницы в Москве: Банк России уже установил курсы на субботу
FRIDAY_AFTERNOON = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
# 00:30 субботы в Екатеринбурге
SATURDAY_MIDNIGHT_IN_YEKATERINBURG = datetime(2026, 12, 4, 19, 30, tzinfo=UTC)
MARCH_1_2028 = date(2028, 3, 1)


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

    with frozen_at(at_noon(MARCH_1_2028)):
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

    assert (result.checked_count, result.operation_count, result.failed_count) == (2, 1, 1)
    assert broken_rule.next_date == date(2026, 11, 5)
    assert read_planned_dates(broken_rule) == []
    assert read_planned_dates(healthy_rule) == [date(2026, 11, 5)]


def test_already_charged_date_is_skipped_after_manual_rollback(card_account: Account, housing: Category) -> None:
    # Параллельные запуски разводит блокировка строки правила, а ключ «правило и плановая дата» страхует от ручной правки:
    # next_date вернули назад, уже начисленная дата второй раз не начисляется, и правило идёт дальше без ошибки
    rule = make_rule(card_account, housing, next_date=date(2026, 11, 5))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()
        RecurringRule.objects.filter(id=rule.id).update(next_date=date(2026, 11, 5))
        repeated_run = apply_due_rules()

    rule.refresh_from_db()

    assert (repeated_run.operation_count, repeated_run.failed_count) == (0, 0)
    assert read_planned_dates(rule) == [date(2026, 11, 5)]
    assert rule.next_date == date(2026, 12, 5)


def test_rule_of_archived_account_is_disabled_instead_of_applied(card_account: Account, housing: Category) -> None:
    # Включённое правило на архивном счёте может остаться только после правки базы вручную: планировщик его выключает
    rule = make_rule(card_account, housing, next_date=date(2026, 11, 5))
    Account.objects.filter(id=card_account.id).update(is_archived=True)

    with frozen_at(at_noon(NOVEMBER_21)):
        result = apply_due_rules()

    rule.refresh_from_db()

    assert result.operation_count == 0
    assert rule.is_active is False
    assert read_planned_dates(rule) == []


def test_run_stops_between_rules_on_request(card_account: Account, housing: Category, salary: Category) -> None:
    first_rule = make_rule(card_account, housing, next_date=date(2026, 11, 5))
    second_rule = make_rule(card_account, salary, name="Зарплата", next_date=date(2026, 11, 5))
    stop_answers = [False, True]

    with frozen_at(at_noon(NOVEMBER_21)):
        result = apply_due_rules(should_stop=lambda: stop_answers.pop(0))

    assert (result.checked_count, result.operation_count, result.is_interrupted) == (1, 1, True)
    assert read_planned_dates(first_rule) == [date(2026, 11, 5)]
    assert read_planned_dates(second_rule) == []


def test_update_rule_reports_a_category_deleted_meanwhile(
    monkeypatch: pytest.MonkeyPatch,
    user: User,
    card_account: Account,
    housing: Category,
) -> None:
    # Внешний ключ проверяется при фиксации: категорию удалили в другой вкладке, пока правка правила шла
    rule = make_rule(card_account, housing)
    repairs = Category.objects.create(user=user, name="Ремонт", kind="expense")

    def delete_category_then_fail(*arguments: object) -> RecurringRule:
        Category.objects.filter(id=repairs.id).delete()

        raise IntegrityError("deferred foreign key violation")

    monkeypatch.setattr(services, "change_rule", delete_category_then_fail)

    with pytest.raises(services.RecurringRuleError) as raised:
        services.update_rule(user, rule.id, {"category_id": repairs.id})

    assert raised.value.field_errors == [("category_id", "Категория не найдена")]


def test_update_rule_raises_an_integrity_error_it_cannot_explain(
    monkeypatch: pytest.MonkeyPatch,
    user: User,
    card_account: Account,
    housing: Category,
) -> None:
    rule = make_rule(card_account, housing)
    unexpected_error = IntegrityError("check violation")
    monkeypatch.setattr(services, "change_rule", mock.Mock(side_effect=unexpected_error))

    with pytest.raises(IntegrityError):
        services.update_rule(user, rule.id, {"amount": Decimal("100.00")})


def test_inactive_rule_is_not_applied(card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, next_date=date(2026, 11, 5), is_active=False)

    with frozen_at(at_noon(NOVEMBER_21)):
        result = apply_due_rules()

    rule.refresh_from_db()

    assert result.checked_count == 0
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

    assert "Проверено правил: 1, создано операций: 1, с ошибкой: 0" in output.getvalue()


def test_rule_on_foreign_account_fixes_the_rate_of_its_plan_date(user: User, housing: Category) -> None:
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    make_rate("USD", date(2026, 10, 31), "80.0000")
    make_rate("USD", date(2026, 11, 7), "82.0000")
    rule = make_rule(dollar_account, housing, amount=Decimal("100.00"), next_date=date(2026, 11, 5))

    with frozen_at(at_noon(NOVEMBER_21)):
        apply_due_rules()

    operation = Operation.objects.select_related("exchange_rate").get(recurring_rule=rule)

    # Плановая дата 5 ноября, поэтому берётся курс 31 октября, а не более поздний курс 7 ноября
    assert operation.exchange_rate.date == date(2026, 10, 31)
    assert operation.amount_rub == Decimal("8000.00")


def test_rule_without_rate_waits_for_the_next_run(user: User, housing: Category) -> None:
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    rule = make_rule(dollar_account, housing, next_date=date(2026, 11, 5))
    logger = mock.Mock()

    with frozen_at(at_noon(NOVEMBER_21)), mock.patch.object(services, "logger", logger):
        result = apply_due_rules()

    rule.refresh_from_db()

    # Курса ещё нет: это ожидаемый отказ, и в журнал идёт одна строка без трассировки
    assert result.failed_count == 1
    assert rule.next_date == date(2026, 11, 5)
    assert not Operation.objects.filter(recurring_rule=rule).exists()
    assert logger.warning.call_args.args[1:] == (rule.id, "Курса валюты счёта на плановую дату нет")
    logger.exception.assert_not_called()


def test_rule_after_midnight_gets_the_rate_set_the_day_before(user: User, housing: Category) -> None:
    # В пятницу днём банк установил курс на субботу, часовая проверка его загрузила, и сразу после полуночи в Екатеринбурге
    # операция правила за субботу фиксирует субботний курс, а не пятничный
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    rule = make_rule(dollar_account, housing, next_date=SATURDAY)
    DailyRatesCheck.objects.create(date=date(2026, 12, 3))

    with mock.patch.object(cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank):
        load_missing_rates(now=FRIDAY_AFTERNOON)

    with frozen_at(SATURDAY_MIDNIGHT_IN_YEKATERINBURG):
        apply_due_rules()

    operation = Operation.objects.select_related("exchange_rate").get(recurring_rule=rule)

    assert operation.date == SATURDAY
    assert operation.exchange_rate.date == SATURDAY
