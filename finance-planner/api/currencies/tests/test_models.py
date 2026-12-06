from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
import pytest

from currencies.models import ExchangeRate
from currencies.tests.factories import FRIDAY, make_rate, SATURDAY, SUNDAY

pytestmark = pytest.mark.django_db

MONDAY = date(2026, 12, 7)


@pytest.mark.parametrize(
    "rate_fields",
    [
        {"currency": "usd", "nominal": 1, "value": Decimal("83.3782")},
        {"currency": "US", "nominal": 1, "value": Decimal("83.3782")},
        {"currency": "USD", "nominal": 0, "value": Decimal("83.3782")},
        {"currency": "USD", "nominal": 1, "value": Decimal("0")},
    ],
    ids=["lowercase-code", "short-code", "zero-nominal", "zero-value"],
)
def test_invalid_rate_is_rejected_by_database(rate_fields: dict[str, object]) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        ExchangeRate.objects.create(date=SATURDAY, **rate_fields)


def test_one_rate_per_currency_and_date() -> None:
    make_rate("USD", SATURDAY, "83.3782")

    with pytest.raises(IntegrityError), transaction.atomic():
        make_rate("USD", SATURDAY, "84.0000")


@pytest.mark.parametrize(
    ("operation_date", "expected_value"),
    [(FRIDAY, Decimal("82.8380")), (SATURDAY, Decimal("83.3782")), (SUNDAY, Decimal("83.3782")), (MONDAY, Decimal("83.3782"))],
    ids=["friday", "saturday", "sunday", "monday"],
)
def test_saturday_rate_lasts_until_monday(operation_date: date, expected_value: Decimal) -> None:
    make_rate("USD", FRIDAY, "82.8380")
    make_rate("USD", SATURDAY, "83.3782")

    assert ExchangeRate.objects.find_rate("USD", operation_date).value == expected_value


def test_no_rate_before_the_first_one() -> None:
    make_rate("USD", SATURDAY, "83.3782")

    assert ExchangeRate.objects.find_rate("USD", FRIDAY) is None


def test_latest_rates_take_one_row_per_currency() -> None:
    make_rate("USD", FRIDAY, "82.8380")
    make_rate("USD", SATURDAY, "83.3782")
    make_rate("EUR", FRIDAY, "90.1000")

    latest_rates = ExchangeRate.objects.latest_by_currency(FRIDAY)
    latest_values = {rate.currency: rate.value for rate in latest_rates}

    assert latest_values == {"EUR": Decimal("90.1000"), "USD": Decimal("82.8380")}


@pytest.mark.parametrize(
    ("amount", "value", "nominal", "expected_rub"),
    [
        (Decimal("100.00"), "83.3782", 1, Decimal("8337.82")),
        (Decimal("1500.00"), "51.8070", 100, Decimal("777.11")),
        (Decimal("0.50"), "0.0100", 1, Decimal("0.01")),
        (Decimal("-0.50"), "0.0100", 1, Decimal("-0.01")),
        (Decimal("250000.00"), "32.4429", 10000, Decimal("811.07")),
    ],
    ids=["dollars", "yen-per-hundred", "half-cent-up", "half-cent-away-from-zero", "dong-per-ten-thousand"],
)
def test_rub_equivalent_is_rounded_half_away_from_zero(amount: Decimal, value: str, nominal: int, expected_rub: Decimal) -> None:
    rate = ExchangeRate(currency="USD", date=SATURDAY, nominal=nominal, value=Decimal(value))

    assert rate.convert_to_rub(amount) == expected_rub
