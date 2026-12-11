from datetime import date
from decimal import Decimal
from http import HTTPStatus

from django.test import Client
from hypothesis import given, settings, strategies
from hypothesis.extra.django import TestCase
import pytest

from currencies.models import ExchangeRate
from currencies.tests.factories import make_rate
from finance_planner.testing import JsonSender
from ledger import services
from ledger.models import Account, build_rub_amount, Category, Operation, Transfer
from ledger.tests.factories import make_account, read_messages
from users.models import User

ACCOUNTS_URL = "/api/accounts"
OPERATIONS_URL = "/api/operations"
TRANSFERS_URL = "/api/transfers"
SATURDAY = date(2026, 11, 14)
SUNDAY = date(2026, 11, 15)
WEDNESDAY = date(2026, 11, 18)
BEFORE_FIRST_RATE = date(2026, 11, 10)
MISSING_RATE_MESSAGE = "Курса валюты счёта на эту дату нет"
EXAMPLE_COUNT = 100


@pytest.fixture
def usd_rates(db: None) -> None:
    make_rate("USD", SATURDAY, "81.0000")
    make_rate("USD", WEDNESDAY, "82.5000")


@pytest.fixture
def dollar_account(user: User) -> Account:
    return Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD", initial_balance=Decimal("100.00"))


def build_expense_body(account: Account, category: Category, operation_date: date, amount: str = "10.00") -> dict[str, object]:
    return {"kind": "expense", "account_id": account.id, "category_id": category.id, "amount": amount, "date": operation_date.isoformat()}


def build_transfer_body(from_account: Account, to_account: Account, **changes: object) -> dict[str, object]:
    body = {"from_account_id": from_account.id, "to_account_id": to_account.id, "amount_out": "100.00", "date": "2026-11-18"}

    return body | changes


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "frozen_now")
class TestForeignAccounts:
    def test_account_needs_a_rate_known_by_users_today(self, send_json: JsonSender) -> None:
        # «Сегодня» у пользователя 21 ноября, а курс евро установлен только на 22-е
        make_rate("EUR", date(2026, 11, 22), "95.0000")
        response = send_json("POST", ACCOUNTS_URL, {"name": "Евро", "kind": "cash", "currency": "EUR"})

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"currency": "Курса этой валюты ещё нет, поэтому счёт в ней пока не открыть"}
        assert not Account.objects.exists()

    @pytest.mark.usefixtures("usd_rates")
    def test_account_in_currency_shows_rouble_balance(self, send_json: JsonSender) -> None:
        response = send_json("POST", ACCOUNTS_URL, {"name": "Доллары", "kind": "cash", "currency": "USD", "initial_balance": "100.00"})
        body = response.json()

        assert response.status_code == HTTPStatus.CREATED
        assert body["currency"] == "USD"
        assert body["balance"] == "100.00"
        assert body["balance_rub"] == "8250.00"
        assert body["rate_date"] == "2026-11-18"

    @pytest.mark.usefixtures("usd_rates")
    def test_total_balance_adds_rouble_equivalents(self, send_json: JsonSender, card_account: Account, dollar_account: Account) -> None:
        response = send_json("GET", ACCOUNTS_URL)
        items = {item["name"]: item for item in response.json()["items"]}

        assert items["Карта"]["balance_rub"] == "1000.00"
        assert items["Карта"]["rate_date"] is None
        assert items["Доллары"]["balance_rub"] == "8250.00"
        assert items["Доллары"]["rate_date"] == "2026-11-18"
        assert response.json()["total_balance"] == "9250.00"


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "frozen_now", "usd_rates")
class TestOperationRates:
    def test_operation_fixes_last_rate_before_its_date(self, send_json: JsonSender, dollar_account: Account, groceries: Category) -> None:
        response = send_json("POST", OPERATIONS_URL, build_expense_body(dollar_account, groceries, SUNDAY, "12.35"))
        body = response.json()

        assert response.status_code == HTTPStatus.CREATED
        assert body["exchange_rate"] == {"date": "2026-11-14", "nominal": 1, "value": "81.0000"}
        assert body["amount_rub"] == "1000.35"

    def test_rouble_operation_has_no_rate(self, send_json: JsonSender, card_account: Account, groceries: Category) -> None:
        response = send_json("POST", OPERATIONS_URL, build_expense_body(card_account, groceries, SUNDAY, "99.90"))

        assert response.json()["exchange_rate"] is None
        assert response.json()["amount_rub"] == "99.90"
        assert Operation.objects.get().exchange_rate is None

    def test_operation_before_the_first_rate_is_rejected(self, send_json: JsonSender, dollar_account: Account, groceries: Category) -> None:
        body = build_expense_body(dollar_account, groceries, BEFORE_FIRST_RATE)
        response = send_json("POST", OPERATIONS_URL, body)

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"date": MISSING_RATE_MESSAGE}
        assert not Operation.objects.exists()

    def test_new_date_fixes_the_rate_again(self, send_json: JsonSender, dollar_account: Account, groceries: Category) -> None:
        operation_id = send_json("POST", OPERATIONS_URL, build_expense_body(dollar_account, groceries, SUNDAY)).json()["id"]
        operation_url = f"{OPERATIONS_URL}/{operation_id}"

        amount_response = send_json("PATCH", operation_url, {"amount": "20.00"})
        date_response = send_json("PATCH", operation_url, {"date": "2026-11-19"})

        assert amount_response.json()["exchange_rate"]["date"] == "2026-11-14"
        assert amount_response.json()["amount_rub"] == "1620.00"
        assert date_response.json()["exchange_rate"]["date"] == "2026-11-18"
        assert date_response.json()["amount_rub"] == "1650.00"

    def test_rate_loaded_later_does_not_change_old_operation(self, send_json: JsonSender, dollar_account: Account, groceries: Category) -> None:
        send_json("POST", OPERATIONS_URL, build_expense_body(dollar_account, groceries, SUNDAY))
        make_rate("USD", date(2026, 11, 15), "90.0000")
        response = send_json("GET", OPERATIONS_URL)

        assert response.json()["items"][0]["exchange_rate"]["value"] == "81.0000"
        assert response.json()["items"][0]["amount_rub"] == "810.00"


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "frozen_now", "usd_rates")
class TestCurrencyTransfers:
    def test_transfer_between_currencies_records_exchange_difference(
        self,
        send_json: JsonSender,
        card_account: Account,
        dollar_account: Account,
    ) -> None:
        # Банк продал 100 долларов за 8 500 рублей, а по курсу ЦБ 82.50 они стоят 8 250: разница 250 рублей ушла на обмен
        body = build_transfer_body(card_account, dollar_account, amount_out="8500.00", amount_in="100.00")
        response = send_json("POST", TRANSFERS_URL, body)
        transfer = Transfer.objects.get()
        operations = {operation.kind: operation for operation in transfer.operations.select_related("exchange_rate")}

        assert response.status_code == HTTPStatus.CREATED
        assert response.json()["amount_in"] == "100.00"
        assert response.json()["exchange_difference"] == "250.00"
        assert operations["transfer_out"].exchange_rate is None
        assert operations["transfer_in"].exchange_rate.value == Decimal("82.5000")
        assert operations["transfer_out"].amount_rub - operations["transfer_in"].amount_rub == transfer.exchange_difference

    def test_selling_currency_at_a_gain_gives_negative_difference(
        self,
        send_json: JsonSender,
        card_account: Account,
        dollar_account: Account,
    ) -> None:
        body = build_transfer_body(dollar_account, card_account, amount_out="10.00", amount_in="830.00")
        response = send_json("POST", TRANSFERS_URL, body)

        assert response.status_code == HTTPStatus.CREATED
        assert response.json()["exchange_difference"] == "-5.00"

    def test_transfer_between_currencies_needs_both_amounts(self, send_json: JsonSender, card_account: Account, dollar_account: Account) -> None:
        response = send_json("POST", TRANSFERS_URL, build_transfer_body(card_account, dollar_account))

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"amount_in": "Для перевода между валютами укажите, сколько зачислено"}
        assert not Transfer.objects.exists()

    def test_transfer_in_one_foreign_currency_has_no_difference(self, send_json: JsonSender, user: User, dollar_account: Account) -> None:
        second_dollar_account = Account.objects.create(user=user, name="Доллары в банке", kind="card", currency="USD")
        response = send_json("POST", TRANSFERS_URL, build_transfer_body(dollar_account, second_dollar_account, amount_out="40.00"))
        rate_dates = set(Operation.objects.values_list("exchange_rate__date", flat=True))

        assert response.json()["amount_in"] == "40.00"
        assert response.json()["exchange_difference"] == "0.00"
        assert rate_dates == {WEDNESDAY}

    def test_transfer_between_two_foreign_currencies_uses_both_rates(self, send_json: JsonSender, user: User, dollar_account: Account) -> None:
        # 100 долларов по 82.50 стоят 8 250 рублей, 85 евро по 95 стоят 8 075: на обмене потеряно 175 рублей
        make_rate("EUR", WEDNESDAY, "95.0000")
        euro_account = Account.objects.create(user=user, name="Евро", kind="cash", currency="EUR")
        body = build_transfer_body(dollar_account, euro_account, amount_in="85.00")
        response = send_json("POST", TRANSFERS_URL, body)
        rate_currencies = set(Operation.objects.values_list("exchange_rate__currency", flat=True))

        assert response.status_code == HTTPStatus.CREATED
        assert response.json()["exchange_difference"] == "175.00"
        assert rate_currencies == {"USD", "EUR"}

    def test_too_large_exchange_difference_is_rejected(self, send_json: JsonSender, card_account: Account, dollar_account: Account) -> None:
        # Каждая сумма укладывается в двенадцать цифр, но разница в рублях вышла бы за предел поля перевода
        body = build_transfer_body(dollar_account, card_account, amount_out="999999999999.99", amount_in="1.00")
        response = send_json("POST", TRANSFERS_URL, body)

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"amount_in": "Курсовая разница вышла больше допустимой, проверьте обе суммы"}
        assert not Transfer.objects.exists()

    def test_transfer_without_rate_on_its_date_is_rejected(self, send_json: JsonSender, card_account: Account, dollar_account: Account) -> None:
        body = build_transfer_body(card_account, dollar_account, amount_in="1.00", date="2026-11-10")
        response = send_json("POST", TRANSFERS_URL, body)

        assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
        assert read_messages(response) == {"date": MISSING_RATE_MESSAGE}
        assert not Operation.objects.exists()


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "usd_rates")
def test_exchange_rates_route_lists_loaded_rates(csrf_client: Client) -> None:
    response = csrf_client.get("/api/exchange-rates")

    assert response.json()["items"] == [{"currency": "USD", "date": "2026-11-18", "nominal": 1, "value": "82.5000"}]


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "frozen_now", "usd_rates")
def test_rate_set_for_a_later_day_is_not_used_yet(csrf_client: Client, dollar_account: Account) -> None:
    # Курс на завтра банк публикует заранее, но в остаток и список курсов он попадает только в свой день
    make_rate("USD", date(2026, 11, 22), "99.0000")
    rates_response = csrf_client.get("/api/exchange-rates")
    account_response = csrf_client.get(f"{ACCOUNTS_URL}/{dollar_account.id}")
    accounts_response = csrf_client.get(ACCOUNTS_URL)
    summary_response = csrf_client.get("/api/summary")

    assert rates_response.json()["items"][0]["date"] == "2026-11-18"
    assert account_response.json()["rate_date"] == "2026-11-18"
    assert account_response.json()["balance_rub"] == "8250.00"
    assert accounts_response.json()["total_balance"] == "8250.00"
    assert summary_response.json()["total_balance"] == "8250.00"


AMOUNTS = strategies.decimals(min_value=Decimal("0.01"), max_value=Decimal("99999.99"), places=2)
RATE_VALUES = strategies.decimals(min_value=Decimal("0.0001"), max_value=Decimal("9999.9999"), places=4)
NOMINALS = strategies.sampled_from([1, 10, 100, 1000, 10000, 1000000])


class TestCurrencyTransferInvariant(TestCase):
    # Тест наследует TestCase из Hypothesis: он откатывает базу после каждого примера, а не один раз на весь тест
    @settings(max_examples=EXAMPLE_COUNT, deadline=None)
    @given(amount_out=AMOUNTS, amount_in=AMOUNTS, rate_value=RATE_VALUES, nominal=NOMINALS)
    def test_transfer_keeps_roubles(self, amount_out: Decimal, amount_in: Decimal, rate_value: Decimal, nominal: int) -> None:
        user = User.objects.create_user("anna", time_zone="Asia/Yekaterinburg")
        rouble_account = make_account(user, name="Карта")
        dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD")
        ExchangeRate.objects.create(currency="USD", date=WEDNESDAY, nominal=nominal, value=rate_value)

        transfer = services.transfer_money(user, dollar_account.id, rouble_account.id, amount_out, amount_in, WEDNESDAY, "")
        operations = {operation.kind: operation for operation in transfer.operations.select_related("exchange_rate")}
        rub_amount_out = operations["transfer_out"].amount_rub
        rub_amount_in = operations["transfer_in"].amount_rub
        sql_rub_amount = build_rub_amount()
        sql_rows = transfer.operations.annotate(rub_amount=sql_rub_amount).values_list("kind", "rub_amount")
        sql_rub_amounts = dict(sql_rows)

        # Списанное в рублях равно зачисленному в рублях плюс курсовая разница: перевод не создаёт и не уничтожает деньги
        self.assertEqual(rub_amount_out, rub_amount_in + transfer.exchange_difference)
        self.assertEqual(rub_amount_in, amount_in)
        # Тот же эквивалент PostgreSQL считает в сводке и бюджетах: округление в базе совпадает с округлением в Python
        self.assertEqual(sql_rub_amounts["transfer_out"], rub_amount_out)


@pytest.mark.django_db
@pytest.mark.usefixtures("signed_in_user", "frozen_now")
def test_balance_uses_the_earliest_rate_when_today_has_none(csrf_client: Client, user: User) -> None:
    # Счёт открыт по курсу 21 ноября, а после смены пояса на западный у пользователя ещё 20-е: остаток всё равно в рублях
    make_rate("USD", date(2026, 11, 21), "90.0000")
    dollar_account = Account.objects.create(user=user, name="Доллары", kind="cash", currency="USD", initial_balance=Decimal("10.00"))
    User.objects.filter(id=user.id).update(time_zone="America/New_York")
    response = csrf_client.get(f"{ACCOUNTS_URL}/{dollar_account.id}")

    assert response.json()["balance_rub"] == "900.00"
    assert response.json()["rate_date"] == "2026-11-21"
