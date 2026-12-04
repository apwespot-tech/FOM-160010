from datetime import date
from decimal import Decimal
from http import HTTPStatus

import pytest

from finance_planner.testing import JsonSender
from ledger.models import Account, Category, Operation, RecurringRule
from ledger.tests.factories import make_account, read_errors, read_messages
from recurring.tests.factories import make_rule, read_planned_dates
from users.models import User

pytestmark = pytest.mark.django_db

RULES_URL = "/api/recurring-rules"
MISSING_ID = 999999
# Сегодня у пользователя из Екатеринбурга по фикстуре frozen_now, это суббота
TODAY = date(2026, 11, 21)


def build_rule_url(rule: RecurringRule) -> str:
    return f"{RULES_URL}/{rule.id}"


def build_rule_body(account: Account, category: Category, **changes: object) -> dict[str, object]:
    body = {
        "name": "Аренда квартиры",
        "account_id": account.id,
        "category_id": category.id,
        "amount": "35000.00",
        "frequency": "monthly",
        "day": 31,
        "start_date": "2026-12-01",
    }

    return body | changes


@pytest.fixture
def housing(db: None) -> Category:
    return Category.objects.get(user=None, kind="expense", name="Жильё")


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_create_rule(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    response = send_json("POST", RULES_URL, build_rule_body(card_account, housing))
    rule = RecurringRule.objects.get()
    response_body = response.json()
    created_at = response_body.pop("created_at")

    expected_body = {
        "id": rule.id,
        "name": "Аренда квартиры",
        "account_id": card_account.id,
        "category_id": housing.id,
        "kind": "expense",
        "amount": "35000.00",
        "frequency": "monthly",
        "day": 31,
        "start_date": "2026-12-01",
        "end_date": None,
        "is_active": True,
        "next_date": "2026-12-31",
    }

    assert response.status_code == HTTPStatus.CREATED
    assert response_body == expected_body
    assert created_at.endswith("Z")
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_rule_starting_in_the_past_does_not_charge_back(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    response = send_json("POST", RULES_URL, build_rule_body(card_account, housing, day=5, start_date="2026-06-01"))

    assert response.json()["next_date"] == "2026-12-05"
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
@pytest.mark.parametrize(("frequency", "day", "expected_next_date"), [("monthly", 21, "2026-12-21"), ("weekly", 6, "2026-11-28")])
def test_rule_due_today_is_applied_at_once(
    send_json: JsonSender,
    card_account: Account,
    housing: Category,
    frequency: str,
    day: int,
    expected_next_date: str,
) -> None:
    body = build_rule_body(card_account, housing, frequency=frequency, day=day, start_date="2026-11-01")
    response = send_json("POST", RULES_URL, body)
    rule = RecurringRule.objects.get()

    assert response.json()["next_date"] == expected_next_date
    assert read_planned_dates(rule) == [TODAY]


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [
        ({"day": 0}, ("day", "greater_than_equal")),
        ({"day": 32}, ("day", "less_than_equal")),
        ({"day": "5"}, ("day", "int_type")),
        ({"frequency": "daily"}, ("frequency", "literal_error")),
        ({"amount": "0"}, ("amount", "greater_than")),
        ({"start_date": "01.12.2026"}, ("start_date", "planner_format")),
        ({"start_date": "9999-12-31"}, ("start_date", "planner_format")),
        ({"name": ""}, ("name", "string_too_short")),
        ({"next_date": "2026-12-31"}, ("next_date", "extra_forbidden")),
        ({"is_active": False}, ("is_active", "extra_forbidden")),
    ],
    ids=[
        "day-zero",
        "day-32",
        "day-string",
        "frequency",
        "amount-zero",
        "start-format",
        "start-year-9999",
        "empty-name",
        "next-date",
        "is-active",
    ],
)
def test_create_rule_rejects_invalid_input(
    send_json: JsonSender,
    card_account: Account,
    housing: Category,
    changes: dict[str, object],
    expected_error: tuple[str, str],
) -> None:
    response = send_json("POST", RULES_URL, build_rule_body(card_account, housing, **changes))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]
    assert not RecurringRule.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("case", ["weekly-day", "end-before-start", "archived-account", "foreign-account", "foreign-category"])
def test_create_rule_checks_rules(
    send_json: JsonSender,
    user: User,
    other_user: User,
    card_account: Account,
    foreign_account: Account,
    housing: Category,
    case: str,
) -> None:
    archived_account = make_account(user, name="Архив", is_archived=True)
    fishing = Category.objects.create(user=other_user, name="Рыбалка", kind="expense")

    bodies = {
        "weekly-day": build_rule_body(card_account, housing, frequency="weekly", day=8),
        "end-before-start": build_rule_body(card_account, housing, end_date="2026-11-30"),
        "archived-account": build_rule_body(archived_account, housing),
        "foreign-account": build_rule_body(foreign_account, housing),
        "foreign-category": build_rule_body(card_account, fishing),
    }

    messages = {
        "weekly-day": {"day": "День недели от 1 до 7, где 1 значит понедельник"},
        "end-before-start": {"end_date": "Конец срока не может быть раньше начала"},
        "archived-account": {"account_id": "Счёт в архиве"},
        "foreign-account": {"account_id": "Счёт не найден"},
        "foreign-category": {"category_id": "Категория не найдена"},
    }

    body = bodies[case]
    expected_messages = messages[case]
    response = send_json("POST", RULES_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == expected_messages
    assert not RecurringRule.objects.exists()


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_rule_without_plan_dates_in_its_term_is_refused(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    # Срок до 15 декабря, а платёж 31-го числа: правило не начислило бы ничего
    response = send_json("POST", RULES_URL, build_rule_body(card_account, housing, end_date="2026-12-15"))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"end_date": "В сроке правила нет ни одной плановой даты, начиная с сегодняшнего дня"}
    assert not RecurringRule.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("field_name", ["frequency", "day", "start_date"])
def test_update_rule_keeps_its_schedule(send_json: JsonSender, card_account: Account, housing: Category, field_name: str) -> None:
    rule = make_rule(card_account, housing)
    new_values = {"frequency": "weekly", "day": 6, "start_date": "2026-02-01"}
    response = send_json("PATCH", build_rule_url(rule), {field_name: new_values[field_name]})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [(field_name, "extra_forbidden")]


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_changing_amount_applies_due_dates_with_old_amount(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 11, 5))
    response = send_json("PATCH", build_rule_url(rule), {"amount": "40000"})
    operation = Operation.objects.get(recurring_rule=rule)

    assert response.status_code == HTTPStatus.OK
    assert response.json()["amount"] == "40000.00"
    assert response.json()["next_date"] == "2026-12-05"
    assert (operation.date, operation.amount) == (date(2026, 11, 5), Decimal("35000.00"))


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_disabling_does_not_apply_due_dates(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 11, 5))
    response = send_json("PATCH", build_rule_url(rule), {"is_active": False, "amount": "40000"})
    rule.refresh_from_db()

    assert response.json()["is_active"] is False
    assert response.json()["next_date"] is None
    assert rule.next_date == date(2026, 11, 5)
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_enabling_skips_the_pause_and_applies_today(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=21, next_date=date(2026, 9, 21), is_active=False)
    response = send_json("PATCH", build_rule_url(rule), {"is_active": True})

    assert response.json()["next_date"] == "2026-12-21"
    assert read_planned_dates(rule) == [TODAY]


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_disabling_and_enabling_on_one_day_charges_once(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    response = send_json("POST", RULES_URL, build_rule_body(card_account, housing, day=21, start_date="2026-11-01"))
    rule_id = response.json()["id"]
    rule_url = f"{RULES_URL}/{rule_id}"
    send_json("PATCH", rule_url, {"is_active": False})
    enabled = send_json("PATCH", rule_url, {"is_active": True})

    assert enabled.json()["next_date"] == "2026-12-21"
    assert Operation.objects.count() == 1


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_extending_the_term_skips_dates_after_the_old_end(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=21, next_date=date(2026, 9, 21), end_date=date(2026, 8, 31))
    response = send_json("PATCH", build_rule_url(rule), {"end_date": "2027-12-31"})

    assert response.json()["next_date"] == "2026-12-21"
    assert read_planned_dates(rule) == [TODAY]


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_removing_the_end_makes_the_rule_endless(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, end_date=date(2027, 1, 31))
    response = send_json("PATCH", build_rule_url(rule), {"end_date": None})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["end_date"] is None


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_enabling_with_archived_account_is_refused(send_json: JsonSender, user: User, housing: Category) -> None:
    archived_account = make_account(user, name="Архив", is_archived=True)
    rule = make_rule(archived_account, housing, is_active=False)
    response = send_json("PATCH", build_rule_url(rule), {"is_active": True})
    rule.refresh_from_db()

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json()["code"] == "account_archived"
    assert rule.is_active is False


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_enabling_together_with_an_active_account(send_json: JsonSender, user: User, card_account: Account, housing: Category) -> None:
    archived_account = make_account(user, name="Архив", is_archived=True)
    rule = make_rule(archived_account, housing, is_active=False)
    response = send_json("PATCH", build_rule_url(rule), {"is_active": True, "account_id": card_account.id})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["account_id"] == card_account.id


@pytest.mark.usefixtures("signed_in_user")
def test_rule_account_and_category_change_keep_currency_and_kind(
    send_json: JsonSender,
    user: User,
    card_account: Account,
    housing: Category,
    salary: Category,
) -> None:
    # Счёт в валюте API пока не открывает, поэтому он создаётся напрямую, как появится после загрузки курсов
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    rule = make_rule(card_account, housing)
    response = send_json("PATCH", build_rule_url(rule), {"account_id": dollar_account.id, "category_id": salary.id})

    expected_messages = {
        "account_id": "Счёт можно сменить только на счёт в той же валюте",
        "category_id": "Категорию правила можно сменить только на категорию того же вида",
    }

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == expected_messages


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("case", ["archived-account", "foreign-account", "missing-account", "foreign-category"])
def test_update_rule_checks_new_account_and_category(
    send_json: JsonSender,
    user: User,
    other_user: User,
    card_account: Account,
    foreign_account: Account,
    housing: Category,
    case: str,
) -> None:
    archived_account = make_account(user, name="Архив", is_archived=True)
    fishing = Category.objects.create(user=other_user, name="Рыбалка", kind="expense")
    rule = make_rule(card_account, housing)

    changes = {
        "archived-account": {"account_id": archived_account.id},
        "foreign-account": {"account_id": foreign_account.id},
        "missing-account": {"account_id": MISSING_ID},
        "foreign-category": {"category_id": fishing.id},
    }

    messages = {
        "archived-account": {"account_id": "Счёт в архиве"},
        "foreign-account": {"account_id": "Счёт не найден"},
        "missing-account": {"account_id": "Счёт не найден"},
        "foreign-category": {"category_id": "Категория не найдена"},
    }

    response = send_json("PATCH", build_rule_url(rule), changes[case])
    rule.refresh_from_db()

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == messages[case]
    assert (rule.account_id, rule.category_id) == (card_account.id, housing.id)


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [
        ({"amount": None}, ("amount", "planner_format")),
        ({"name": None}, ("name", "string_type")),
        ({"is_active": None}, ("is_active", "bool_type")),
        ({"end_date": "9999-12-31"}, ("end_date", "planner_format")),
    ],
    ids=["amount-null", "name-null", "is-active-null", "end-year-9999"],
)
def test_update_rule_rejects_invalid_values(
    send_json: JsonSender,
    card_account: Account,
    housing: Category,
    changes: dict[str, object],
    expected_error: tuple[str, str],
) -> None:
    # Явный null допустим только у конца срока, остальные поля обязательны
    rule = make_rule(card_account, housing)
    response = send_json("PATCH", build_rule_url(rule), changes)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]


@pytest.mark.usefixtures("signed_in_user")
def test_archiving_account_turns_its_rules_off(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing)
    send_json("PATCH", f"/api/accounts/{card_account.id}", {"is_archived": True})
    rule.refresh_from_db()
    was_active_after_archiving = rule.is_active
    send_json("PATCH", f"/api/accounts/{card_account.id}", {"is_archived": False})
    rule.refresh_from_db()

    assert was_active_after_archiving is False
    assert rule.is_active is False


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_deleting_rule_keeps_its_operations(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 11, 5))
    send_json("PATCH", build_rule_url(rule), {"name": "Аренда до переезда"})
    response = send_json("DELETE", build_rule_url(rule))
    operation = Operation.objects.get()

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not RecurringRule.objects.exists()
    assert operation.recurring_rule_id is None
    assert operation.planned_date == date(2026, 11, 5)


@pytest.mark.usefixtures("signed_in_user")
def test_account_and_category_of_a_rule_are_not_deleted(send_json: JsonSender, user: User, card_account: Account) -> None:
    hobby = Category.objects.create(user=user, name="Хобби", kind="expense")
    make_rule(card_account, hobby)
    account_response = send_json("DELETE", f"/api/accounts/{card_account.id}")
    category_response = send_json("DELETE", f"/api/categories/{hobby.id}")

    assert account_response.status_code == HTTPStatus.CONFLICT
    assert account_response.json()["code"] == "account_in_use"
    assert category_response.status_code == HTTPStatus.CONFLICT
    assert category_response.json()["detail"] == "Категорию нельзя удалить: на неё ссылаются операции или правила"


@pytest.mark.usefixtures("signed_in_user")
def test_list_rules_is_sorted_and_isolated(send_json: JsonSender, card_account: Account, foreign_account: Account, housing: Category) -> None:
    first = make_rule(card_account, housing, name="Аренда")
    second = make_rule(card_account, housing, name="Интернет")
    make_rule(foreign_account, housing, name="Чужое правило")
    response = send_json("GET", RULES_URL)

    assert response.status_code == HTTPStatus.OK
    assert [item["id"] for item in response.json()["items"]] == [first.id, second.id]


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_foreign_rule_is_not_found(send_json: JsonSender, foreign_account: Account, housing: Category, method: str) -> None:
    foreign_rule = make_rule(foreign_account, housing, name="Чужое правило")
    body = {"amount": "1.00"} if method == "PATCH" else None
    response = send_json(method, build_rule_url(foreign_rule), body)
    foreign_rule.refresh_from_db()

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["code"] == "not_found"
    assert foreign_rule.amount == Decimal("35000.00")


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_operation_shows_the_rule_that_created_it(send_json: JsonSender, card_account: Account, housing: Category) -> None:
    rule = make_rule(card_account, housing, day=5, next_date=date(2026, 11, 5))
    send_json("PATCH", build_rule_url(rule), {"name": "Аренда квартиры"})
    items = send_json("GET", "/api/operations").json()["items"]

    assert [item["recurring_rule_id"] for item in items] == [rule.id]
