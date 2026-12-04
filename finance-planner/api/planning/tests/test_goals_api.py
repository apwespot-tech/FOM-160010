from datetime import date
from decimal import Decimal
from http import HTTPStatus

import pytest

from finance_planner.testing import JsonSender
from ledger.models import Account, Category
from ledger.tests.factories import make_account, make_operation, read_errors, read_messages
from planning.models import Goal
from planning.services import measure_goal_progress
from users.models import User

pytestmark = pytest.mark.django_db

GOALS_URL = "/api/goals"
# Сегодня у пользователя из Екатеринбурга по фикстуре frozen_now
USER_TODAY = date(2026, 11, 21)


def build_goal_url(goal: Goal) -> str:
    return f"{GOALS_URL}/{goal.id}"


def make_goal(user: User, account: Account | None = None, **values: object) -> Goal:
    goal_values = {"name": "Отпуск", "target_amount": Decimal("120000.00"), "deadline": date(2027, 6, 1), "saved_amount": Decimal("0")}

    return Goal.objects.create(user=user, account=account, **(goal_values | values))


def build_unsuitable_accounts(user: User, foreign_account: Account, card_account: Account) -> dict[str, tuple[int, str]]:
    archived_account = make_account(user, name="Старая копилка", kind="savings", is_archived=True)
    # Счёт в валюте API пока не открывает, поэтому он создаётся напрямую, как появится после загрузки курсов
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="savings", currency="USD")

    return {
        "foreign": (foreign_account.id, "Счёт не найден"),
        "archived": (archived_account.id, "Счёт в архиве"),
        "dollar": (dollar_account.id, "Цель привязывается только к рублёвому счёту"),
        "card": (card_account.id, "Цель привязывается только к накопительному счёту"),
        "missing": (card_account.id + 1000, "Счёт не найден"),
    }


@pytest.fixture
def savings_account(user: User) -> Account:
    return make_account(user, name="Копилка", kind="savings", initial_balance="30000.00")


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_create_goal_with_account(send_json: JsonSender, savings_account: Account) -> None:
    body = {"name": "Отпуск", "target_amount": "120000.00", "deadline": "2027-06-01", "account_id": savings_account.id}
    response = send_json("POST", GOALS_URL, body)
    goal = Goal.objects.get()
    response_body = response.json()
    created_at = response_body.pop("created_at")

    expected_body = {
        "id": goal.id,
        "name": "Отпуск",
        "target_amount": "120000.00",
        "deadline": "2027-06-01",
        "account_id": savings_account.id,
        "saved_amount": "0.00",
        "current_amount": "30000.00",
        "remaining_amount": "90000.00",
        "progress_percent": 25,
        "months_left": 7,
        "monthly_amount": "12857.15",
        "is_reached": False,
        "is_overdue": False,
    }

    assert response.status_code == HTTPStatus.CREATED
    assert response_body == expected_body
    assert created_at.endswith("Z")


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_create_goal_without_account_counts_saved_amount(send_json: JsonSender) -> None:
    body = {"name": "Ноутбук", "target_amount": "90000", "deadline": "2027-02-15", "saved_amount": "15000.50"}
    response = send_json("POST", GOALS_URL, body)

    assert response.status_code == HTTPStatus.CREATED
    assert response.json()["account_id"] is None
    assert response.json()["current_amount"] == "15000.50"
    assert response.json()["remaining_amount"] == "74999.50"
    assert response.json()["months_left"] == 3
    assert response.json()["monthly_amount"] == "24999.84"


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_goal_progress_follows_account_balance(send_json: JsonSender, user: User, savings_account: Account, salary: Category) -> None:
    goal = make_goal(user, savings_account, saved_amount=Decimal("99999.00"))
    make_operation(savings_account, salary, "6000.00", operation_date=date(2026, 11, 20))
    response = send_json("GET", build_goal_url(goal))

    assert response.status_code == HTTPStatus.OK
    assert response.json()["current_amount"] == "36000.00"
    assert response.json()["progress_percent"] == 30


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_reached_goal(send_json: JsonSender, user: User) -> None:
    goal = make_goal(user, target_amount=Decimal("1000.00"), saved_amount=Decimal("1500.00"), deadline=date(2026, 10, 1))
    body = send_json("GET", build_goal_url(goal)).json()

    assert body["is_reached"] is True
    assert body["is_overdue"] is False
    assert body["progress_percent"] == 150
    assert body["remaining_amount"] == "0.00"
    assert body["monthly_amount"] == "0.00"


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
@pytest.mark.parametrize(
    ("deadline", "expected_months", "expected_overdue"),
    [(date(2026, 10, 31), 0, True), (date(2026, 11, 21), 0, False), (date(2026, 11, 30), 0, False), (date(2026, 12, 1), 1, False)],
    ids=["past", "today", "this-month", "next-month"],
)
def test_goal_deadline_near_today(send_json: JsonSender, user: User, deadline: date, expected_months: int, expected_overdue: bool) -> None:
    goal = make_goal(user, target_amount=Decimal("1000.00"), saved_amount=Decimal("400.00"), deadline=deadline)
    body = send_json("GET", build_goal_url(goal)).json()

    assert body["months_left"] == expected_months
    assert body["is_overdue"] is expected_overdue
    # Срок в этом месяце или в прошлом: откладывать нужно весь остаток сразу
    assert body["monthly_amount"] == "600.00"


def test_progress_rounds_monthly_amount_up_and_percent_down() -> None:
    progress = measure_goal_progress(Decimal("100.00"), Decimal("33.33"), date(2027, 2, 1), date(2026, 11, 30))

    assert progress.progress_percent == 33
    assert progress.months_left == 3
    assert progress.monthly_amount == Decimal("22.23")


def test_progress_of_negative_balance_starts_at_zero() -> None:
    progress = measure_goal_progress(Decimal("1000.00"), Decimal("-250.00"), date(2027, 1, 1), date(2026, 11, 30))

    assert progress.progress_percent == 0
    assert progress.remaining_amount == Decimal("1250.00")


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_list_goals_is_sorted_by_deadline_and_isolated(send_json: JsonSender, user: User, other_user: User) -> None:
    later = make_goal(user, name="Машина", deadline=date(2028, 1, 1))
    sooner = make_goal(user, name="Отпуск", deadline=date(2027, 6, 1))
    make_goal(other_user, name="Чужая цель", deadline=date(2026, 12, 1))
    response = send_json("GET", GOALS_URL)

    assert response.status_code == HTTPStatus.OK
    assert [item["id"] for item in response.json()["items"]] == [sooner.id, later.id]


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("account_case", ["foreign", "archived", "dollar", "card", "missing", "taken"])
def test_create_goal_rejects_unsuitable_account(
    send_json: JsonSender,
    user: User,
    foreign_account: Account,
    card_account: Account,
    savings_account: Account,
    account_case: str,
) -> None:
    make_goal(user, savings_account, name="Подушка")
    accounts = build_unsuitable_accounts(user, foreign_account, card_account)
    accounts["taken"] = (savings_account.id, "К этому счёту уже привязана цель")
    account_id, expected_message = accounts[account_case]
    body = {"name": "Отпуск", "target_amount": "1000.00", "deadline": "2027-06-01", "account_id": account_id}
    response = send_json("POST", GOALS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"account_id": expected_message}
    assert Goal.objects.count() == 1


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("account_case", ["foreign", "archived", "dollar", "card", "missing", "taken"])
def test_update_goal_rejects_unsuitable_account(
    send_json: JsonSender,
    user: User,
    foreign_account: Account,
    card_account: Account,
    savings_account: Account,
    account_case: str,
) -> None:
    # У правки своя ветка проверки: цель не мешает самой себе, а другая цель на том же счёте мешает
    goal = make_goal(user)
    make_goal(user, savings_account, name="Подушка")
    accounts = build_unsuitable_accounts(user, foreign_account, card_account)
    accounts["taken"] = (savings_account.id, "К этому счёту уже привязана цель")
    account_id, expected_message = accounts[account_case]
    response = send_json("PATCH", build_goal_url(goal), {"account_id": account_id})
    goal.refresh_from_db()

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"account_id": expected_message}
    assert goal.account_id is None


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [
        ({"name": ""}, ("name", "string_too_short")),
        ({"name": "ц" * 101}, ("name", "string_too_long")),
        ({"target_amount": "0"}, ("target_amount", "greater_than")),
        ({"target_amount": 1000}, ("target_amount", "planner_format")),
        ({"saved_amount": "-1.00"}, ("saved_amount", "planner_format")),
        ({"deadline": "01.06.2027"}, ("deadline", "planner_format")),
        ({"deadline": "9999-12-31"}, ("deadline", "planner_format")),
        ({"account_id": "5"}, ("account_id", "int_type")),
        ({"progress_percent": 10}, ("progress_percent", "extra_forbidden")),
    ],
    ids=[
        "empty-name",
        "long-name",
        "zero-target",
        "target-number",
        "negative-saved",
        "deadline-format",
        "deadline-year",
        "account-string",
        "extra-field",
    ],
)
def test_create_goal_rejects_invalid_input(send_json: JsonSender, changes: dict[str, object], expected_error: tuple[str, str]) -> None:
    body = {"name": "Отпуск", "target_amount": "1000.00", "deadline": "2027-06-01"} | changes
    response = send_json("POST", GOALS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]
    assert not Goal.objects.exists()


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_update_goal_fields(send_json: JsonSender, user: User) -> None:
    goal = make_goal(user, saved_amount=Decimal("1000.00"))
    body = {"name": "Отпуск у моря", "target_amount": "2000", "deadline": "2027-01-15", "saved_amount": "500.00"}
    response = send_json("PATCH", build_goal_url(goal), body)

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == "Отпуск у моря"
    assert response.json()["current_amount"] == "500.00"
    assert response.json()["remaining_amount"] == "1500.00"
    assert response.json()["months_left"] == 2


@pytest.mark.usefixtures("signed_in_user")
def test_update_goal_links_and_unlinks_account(send_json: JsonSender, user: User, savings_account: Account) -> None:
    goal = make_goal(user, saved_amount=Decimal("700.00"))
    linked = send_json("PATCH", build_goal_url(goal), {"account_id": savings_account.id})
    unlinked = send_json("PATCH", build_goal_url(goal), {"account_id": None})

    assert linked.json()["account_id"] == savings_account.id
    assert linked.json()["current_amount"] == "30000.00"
    assert unlinked.json()["account_id"] is None
    assert unlinked.json()["current_amount"] == "700.00"


@pytest.mark.usefixtures("signed_in_user")
def test_update_goal_keeps_its_archived_account(send_json: JsonSender, user: User, savings_account: Account) -> None:
    goal = make_goal(user, savings_account)
    savings_account.is_archived = True
    savings_account.save(update_fields=["is_archived"])
    response = send_json("PATCH", build_goal_url(goal), {"account_id": savings_account.id, "name": "Подушка"})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == "Подушка"


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [({"name": None}, ("name", "string_type")), ({"saved_amount": None}, ("saved_amount", "planner_format"))],
    ids=["name", "saved-amount"],
)
def test_update_goal_rejects_null_for_required_fields(
    send_json: JsonSender,
    user: User,
    changes: dict[str, object],
    expected_error: tuple[str, str],
) -> None:
    goal = make_goal(user)
    response = send_json("PATCH", build_goal_url(goal), changes)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]


@pytest.mark.usefixtures("signed_in_user")
def test_update_goal_with_empty_body_changes_nothing(send_json: JsonSender, user: User) -> None:
    goal = make_goal(user)
    response = send_json("PATCH", build_goal_url(goal), {})

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == "Отпуск"


@pytest.mark.usefixtures("signed_in_user")
def test_delete_goal_releases_account(send_json: JsonSender, user: User, savings_account: Account) -> None:
    goal = make_goal(user, savings_account)
    response = send_json("DELETE", build_goal_url(goal))
    account_response = send_json("DELETE", f"/api/accounts/{savings_account.id}")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Goal.objects.exists()
    assert account_response.status_code == HTTPStatus.NO_CONTENT


@pytest.mark.usefixtures("signed_in_user")
def test_account_with_goal_is_not_deleted(send_json: JsonSender, user: User, savings_account: Account) -> None:
    make_goal(user, savings_account)
    response = send_json("DELETE", f"/api/accounts/{savings_account.id}")

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json()["code"] == "account_in_use"
    assert Account.objects.filter(id=savings_account.id).exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_foreign_goal_is_not_found(send_json: JsonSender, other_user: User, method: str) -> None:
    foreign_goal = make_goal(other_user)
    body = {"name": "Взлом"} if method == "PATCH" else None
    response = send_json(method, build_goal_url(foreign_goal), body)
    foreign_goal.refresh_from_db()

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert foreign_goal.name == "Отпуск"
