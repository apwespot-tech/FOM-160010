from datetime import date, timedelta
from decimal import Decimal
from http import HTTPStatus

from django.db import connection
from django.http import HttpResponse
from django.test.utils import CaptureQueriesContext
import pytest

from finance_planner.testing import JsonSender
from ledger import services
from ledger.models import Account, Category, Operation, Transfer
from ledger.tests.factories import make_account, make_operation, make_transfer, read_errors, read_messages
from users.models import User

pytestmark = pytest.mark.django_db

TRANSFERS_URL = "/api/transfers"
ACCOUNTS_URL = "/api/accounts"
USER_TODAY = date(2026, 11, 21)
PAGE_SIZE = 50
PAGED_TRANSFER_COUNT = 52


def build_transfer_url(transfer: Transfer) -> str:
    return f"{TRANSFERS_URL}/{transfer.id}"


def build_transfer_body(from_account: Account, to_account: Account, **changes: object) -> dict[str, object]:
    body = {"from_account_id": from_account.id, "to_account_id": to_account.id, "amount_out": "300.5", "date": "2026-11-18"}

    return body | changes


def read_balances(send_json: JsonSender) -> dict[str, str]:
    response = send_json("GET", ACCOUNTS_URL)

    return {item["name"]: item["balance"] for item in response.json()["items"]}


def read_total_balance(send_json: JsonSender) -> str:
    return send_json("GET", ACCOUNTS_URL).json()["total_balance"]


def read_item_ids(response: HttpResponse) -> list[int]:
    return [item["id"] for item in response.json()["items"]]


@pytest.fixture
def savings_account(user: User) -> Account:
    return make_account(user, name="Копилка", kind="savings", initial_balance="50.00")


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    body = build_transfer_body(card_account, savings_account, note=" В копилку ")
    response = send_json("POST", TRANSFERS_URL, body)
    transfer = Transfer.objects.get()
    response_body = response.json()
    created_at = response_body.pop("created_at")

    expected_body = {
        "id": transfer.id,
        "from_account_id": card_account.id,
        "to_account_id": savings_account.id,
        "amount_out": "300.50",
        "amount_in": "300.50",
        "exchange_difference": "0.00",
        "date": "2026-11-18",
        "note": "В копилку",
    }

    assert response.status_code == HTTPStatus.CREATED
    assert response_body == expected_body
    assert created_at.endswith("Z")
    assert transfer.user_id == card_account.user_id


@pytest.mark.usefixtures("signed_in_user")
def test_transfer_creates_two_operations_of_one_transfer(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, savings_account, note="В копилку"))
    transfer_id = response.json()["id"]
    operations = {operation.kind: operation for operation in Operation.objects.all()}

    assert set(operations) == {"transfer_out", "transfer_in"}
    assert {operation.transfer_id for operation in operations.values()} == {transfer_id}
    assert operations["transfer_out"].account_id == card_account.id
    assert operations["transfer_in"].account_id == savings_account.id
    assert {operation.amount for operation in operations.values()} == {Decimal("300.50")}
    assert {operation.date for operation in operations.values()} == {date(2026, 11, 18)}
    assert {operation.note for operation in operations.values()} == {"В копилку"}
    assert {operation.category_id for operation in operations.values()} == {None}
    assert {operation.user_id for operation in operations.values()} == {card_account.user_id}


@pytest.mark.usefixtures("signed_in_user")
def test_transfer_keeps_total_balance(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    total_before = read_total_balance(send_json)
    response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, savings_account, amount_out="1000"))

    assert response.status_code == HTTPStatus.CREATED
    assert read_total_balance(send_json) == total_before == "1050.00"
    assert read_balances(send_json) == {"Карта": "0.00", "Копилка": "1050.00"}


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_accepts_equal_amount_in(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    body = build_transfer_body(card_account, savings_account, amount_out="300.50", amount_in="300.5")
    response = send_json("POST", TRANSFERS_URL, body)

    assert response.status_code == HTTPStatus.CREATED
    assert response.json()["amount_in"] == "300.50"


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_rejects_other_amount_in(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    body = build_transfer_body(card_account, savings_account, amount_in="300.00")
    response = send_json("POST", TRANSFERS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [("amount_in", "planner_rule")]
    assert read_messages(response) == {"amount_in": "При одной валюте сумма зачисления равна сумме списания"}
    assert not Transfer.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_rejects_same_account(send_json: JsonSender, card_account: Account) -> None:
    response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, card_account))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"to_account_id": "Счёт зачисления совпадает со счётом списания"}
    assert not Transfer.objects.exists()
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("changes", "expected_error"),
    [
        ({"amount_out": 300.5}, ("amount_out", "planner_format")),
        ({"amount_out": "-300.00"}, ("amount_out", "planner_format")),
        ({"amount_out": "0"}, ("amount_out", "greater_than")),
        ({"amount_in": None}, ("amount_in", "planner_format")),
        ({"amount_in": "0.00"}, ("amount_in", "greater_than")),
        ({"date": "18.11.2026"}, ("date", "planner_format")),
        ({"from_account_id": "3"}, ("from_account_id", "int_type")),
        ({"to_account_id": None}, ("to_account_id", "int_type")),
        ({"note": "з" * 256}, ("note", "string_too_long")),
        ({"note": "\x00"}, ("note", "planner_format")),
        ({"exchange_difference": "0.00"}, ("exchange_difference", "extra_forbidden")),
    ],
    ids=[
        "amount-number",
        "amount-negative",
        "amount-zero",
        "amount-in-null",
        "amount-in-zero",
        "date-format",
        "account-string",
        "account-null",
        "long-note",
        "null-character",
        "extra-field",
    ],
)
def test_create_transfer_rejects_invalid_input(
    send_json: JsonSender,
    card_account: Account,
    savings_account: Account,
    changes: dict[str, object],
    expected_error: tuple[str, str],
) -> None:
    body = build_transfer_body(card_account, savings_account) | changes
    response = send_json("POST", TRANSFERS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert response.json()["code"] == "validation_error"
    assert read_errors(response) == [expected_error]
    assert not Transfer.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_rejects_foreign_and_missing_accounts(send_json: JsonSender, card_account: Account, foreign_account: Account) -> None:
    foreign_response = send_json("POST", TRANSFERS_URL, build_transfer_body(foreign_account, card_account))
    missing_body = build_transfer_body(card_account, card_account, to_account_id=card_account.id + 1000)
    missing_response = send_json("POST", TRANSFERS_URL, missing_body)

    assert foreign_response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(foreign_response) == {"from_account_id": "Счёт не найден"}
    assert read_messages(missing_response) == {"to_account_id": "Счёт не найден"}
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_rejects_archived_accounts(send_json: JsonSender, user: User, card_account: Account) -> None:
    archived_account = make_account(user, name="Архив", is_archived=True)
    outgoing_response = send_json("POST", TRANSFERS_URL, build_transfer_body(archived_account, card_account))
    incoming_response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, archived_account))

    assert read_messages(outgoing_response) == {"from_account_id": "Счёт в архиве"}
    assert read_messages(incoming_response) == {"to_account_id": "Счёт в архиве"}
    assert not Transfer.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
def test_create_transfer_rejects_other_currency(send_json: JsonSender, user: User, card_account: Account) -> None:
    # Счёт в валюте API пока не открывает, поэтому он создаётся напрямую, как появится после загрузки курсов
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, dollar_account))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"to_account_id": "Перевод между счетами в разных валютах пока недоступен"}


@pytest.mark.usefixtures("signed_in_user")
def test_other_currency_hides_the_amount_comparison(send_json: JsonSender, user: User, card_account: Account) -> None:
    # Суммы сверяются только при одной валюте: вторая ошибка противоречила бы первой
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
    body = build_transfer_body(card_account, dollar_account, amount_in="80.00")
    response = send_json("POST", TRANSFERS_URL, body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(response) == {"to_account_id": "Перевод между счетами в разных валютах пока недоступен"}


@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_create_transfer_checks_users_today(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    tomorrow = USER_TODAY + timedelta(days=1)
    today_body = build_transfer_body(card_account, savings_account, date=USER_TODAY.isoformat())
    tomorrow_body = build_transfer_body(card_account, savings_account, date=tomorrow.isoformat())
    today_response = send_json("POST", TRANSFERS_URL, today_body)
    tomorrow_response = send_json("POST", TRANSFERS_URL, tomorrow_body)

    assert today_response.status_code == HTTPStatus.CREATED
    assert tomorrow_response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_messages(tomorrow_response) == {"date": "Дата не может быть позже сегодняшнего дня"}


@pytest.mark.usefixtures("signed_in_user")
def test_list_transfers_is_paged_newest_first(
    send_json: JsonSender,
    card_account: Account,
    savings_account: Account,
    foreign_account: Account,
    other_user: User,
) -> None:
    first_date = date(2026, 9, 1)
    transfers = []

    for day_number in range(PAGED_TRANSFER_COUNT):
        transfer_date = first_date + timedelta(days=day_number)
        transfers.append(make_transfer(card_account, savings_account, "1.00", operation_date=transfer_date))

    make_transfer(foreign_account, make_account(other_user, name="Чужая копилка"), "5.00")
    first_page = send_json("GET", TRANSFERS_URL)
    second_page = send_json("GET", f"{TRANSFERS_URL}?page=2")
    newest_ids = [transfer.id for transfer in reversed(transfers)]

    assert first_page.status_code == HTTPStatus.OK
    assert first_page.json()["count"] == PAGED_TRANSFER_COUNT
    assert read_item_ids(first_page) == newest_ids[:PAGE_SIZE]
    assert read_item_ids(second_page) == newest_ids[PAGE_SIZE:]


@pytest.mark.usefixtures("signed_in_user")
def test_list_transfers_orders_same_day_by_id(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    first = make_transfer(card_account, savings_account, "1.00")
    second = make_transfer(savings_account, card_account, "2.00")
    response = send_json("GET", TRANSFERS_URL)

    assert read_item_ids(response) == [second.id, first.id]


@pytest.mark.usefixtures("signed_in_user")
def test_read_transfer(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    transfer = make_transfer(card_account, savings_account, "42.00")
    response = send_json("GET", build_transfer_url(transfer))

    assert response.status_code == HTTPStatus.OK
    assert response.json()["amount_out"] == "42.00"


@pytest.mark.usefixtures("signed_in_user")
def test_delete_transfer_removes_both_operations(send_json: JsonSender, card_account: Account, savings_account: Account, groceries: Category) -> None:
    expense = make_operation(card_account, groceries, "100.00")
    created = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, savings_account, amount_out="500"))
    transfer = Transfer.objects.get(id=created.json()["id"])
    response = send_json("DELETE", build_transfer_url(transfer))

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Transfer.objects.exists()
    assert list(Operation.objects.all()) == [expense]
    assert read_balances(send_json) == {"Карта": "900.00", "Копилка": "50.00"}


@pytest.mark.usefixtures("signed_in_user")
def test_delete_transfer_of_archived_account(send_json: JsonSender, card_account: Account, savings_account: Account) -> None:
    transfer = make_transfer(card_account, savings_account, "10.00")
    savings_account.is_archived = True
    savings_account.save(update_fields=["is_archived"])
    response = send_json("DELETE", build_transfer_url(transfer))

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not Operation.objects.exists()


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("method", ["GET", "DELETE"])
def test_foreign_transfer_is_not_found(send_json: JsonSender, foreign_account: Account, other_user: User, method: str) -> None:
    foreign_transfer = make_transfer(foreign_account, make_account(other_user, name="Чужая копилка"), "77.00")
    response = send_json(method, build_transfer_url(foreign_transfer))

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["code"] == "not_found"
    assert Transfer.objects.filter(id=foreign_transfer.id).exists()


def test_failure_after_first_write_leaves_no_half_transfer(
    monkeypatch: pytest.MonkeyPatch,
    user: User,
    card_account: Account,
    savings_account: Account,
) -> None:
    # Сбой имитируется после записи перевода и списания, до зачисления: транзакция должна откатить обе записи
    create_operation = services.create_transfer_operation

    def fail_on_incoming(transfer: Transfer, account: Account, kind: str, amount: Decimal) -> Operation:
        if kind == "transfer_in":
            raise RuntimeError("сбой посреди перевода")

        return create_operation(transfer, account, kind, amount)

    monkeypatch.setattr(services, "create_transfer_operation", fail_on_incoming)

    with pytest.raises(RuntimeError):
        services.transfer_money(user, card_account.id, savings_account.id, Decimal("100.00"), None, date(2026, 11, 18), "")

    assert not Transfer.objects.exists()
    assert not Operation.objects.exists()


def test_transfer_locks_accounts_in_id_order(user: User, card_account: Account, savings_account: Account) -> None:
    with CaptureQueriesContext(connection) as context:
        services.transfer_money(user, savings_account.id, card_account.id, Decimal("10.00"), None, date(2026, 11, 18), "")

    locking_queries = [query["sql"] for query in context.captured_queries if "FOR UPDATE" in query["sql"]]

    assert len(locking_queries) == 1
    assert 'ORDER BY "ledger_account"."id" ASC' in locking_queries[0]
    assert "SUM(" not in locking_queries[0]
