from datetime import datetime, UTC
from http import HTTPStatus
from unittest import mock

from django.test import Client
import pytest

from currencies.tests.factories import FRIDAY, make_rate, SATURDAY
from ledger.tests.factories import read_errors

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("signed_in_user")]

RATES_URL = "/api/exchange-rates"
# Утро 6 декабря в Екатеринбурге: курсы на 4 и 5 декабря уже действуют
DECEMBER_6_MORNING = datetime(2026, 12, 6, 4, 0, tzinfo=UTC)


@pytest.fixture
def rates() -> None:
    make_rate("USD", FRIDAY, "82.8380")
    make_rate("USD", SATURDAY, "83.3782")
    make_rate("JPY", FRIDAY, "51.5000", nominal=100)
    make_rate("CNY", SATURDAY, "11.7200")


@pytest.mark.usefixtures("rates")
def test_latest_rate_of_each_currency_without_date(csrf_client: Client) -> None:
    with mock.patch("django.utils.timezone.now", return_value=DECEMBER_6_MORNING):
        response = csrf_client.get(RATES_URL)

    assert response.status_code == HTTPStatus.OK

    assert response.json() == {
        "items": [
            {"currency": "CNY", "date": "2026-12-05", "nominal": 1, "value": "11.7200"},
            {"currency": "JPY", "date": "2026-12-04", "nominal": 100, "value": "51.5000"},
            {"currency": "USD", "date": "2026-12-05", "nominal": 1, "value": "83.3782"},
        ],
    }


@pytest.mark.usefixtures("rates")
def test_rates_on_date_take_the_last_rate_before_it(csrf_client: Client) -> None:
    response = csrf_client.get(RATES_URL, {"date": "2026-12-04"})
    currencies = [item["currency"] for item in response.json()["items"]]
    usd_item = response.json()["items"][-1]

    assert currencies == ["JPY", "USD"]
    assert usd_item == {"currency": "USD", "date": "2026-12-04", "nominal": 1, "value": "82.8380"}


@pytest.mark.usefixtures("rates")
def test_rate_of_one_currency(csrf_client: Client) -> None:
    response = csrf_client.get(RATES_URL, {"currency": "USD", "date": "2026-12-07"})

    assert response.json()["items"] == [{"currency": "USD", "date": "2026-12-05", "nominal": 1, "value": "83.3782"}]


@pytest.mark.usefixtures("rates")
def test_currency_without_rates_gives_empty_list(csrf_client: Client) -> None:
    response = csrf_client.get(RATES_URL, {"currency": "XYZ", "date": "2026-12-07"})

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": []}


@pytest.mark.usefixtures("rates")
def test_no_rate_before_the_first_one_gives_empty_list(csrf_client: Client) -> None:
    response = csrf_client.get(RATES_URL, {"date": "2026-12-01"})

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": []}


@pytest.mark.parametrize(
    ("query", "expected_error"),
    [
        ({"currency": "usd"}, ("currency", "planner_format")),
        ({"date": "05.12.2026"}, ("date", "planner_format")),
        ({"date": "3026-01-01"}, ("date", "planner_format")),
    ],
    ids=["lowercase-currency", "russian-date", "year-out-of-range"],
)
def test_bad_parameters_are_rejected(csrf_client: Client, query: dict[str, str], expected_error: tuple[str, str]) -> None:
    response = csrf_client.get(RATES_URL, query)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert read_errors(response) == [expected_error]
