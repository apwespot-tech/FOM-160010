from datetime import date
from decimal import Decimal
from unittest import mock

import pytest

from currencies import services
from currencies.cbr_client import DailyRates, ParsedRate, RateFormatError, RateSourceError
from currencies.models import ExchangeRate
from currencies.tests.factories import (
    FRIDAY,
    FRIDAY_RESPONSE,
    make_rate,
    read_daily_fixture,
    read_usd_history,
    SATURDAY,
    SATURDAY_RESPONSE,
    SUNDAY,
)

pytestmark = pytest.mark.django_db

THURSDAY = date(2026, 12, 3)


def answer_like_the_bank(on_date: date) -> DailyRates:
    # Так отвечает Банк России: на пятницу пятничные курсы, на субботу и любой следующий день последние, субботние
    if on_date <= FRIDAY:
        return read_daily_fixture(FRIDAY_RESPONSE)

    return read_daily_fixture(SATURDAY_RESPONSE)


def count_rates(rate_date: date) -> int:
    return ExchangeRate.objects.filter(date=rate_date).count()


def test_new_rates_are_saved_and_repeats_are_skipped() -> None:
    daily_rates = read_daily_fixture(SATURDAY_RESPONSE)

    first_count = services.save_rates(daily_rates.rates)
    second_count = services.save_rates(daily_rates.rates)

    assert first_count == 54
    assert second_count == 0
    assert count_rates(SATURDAY) == 54


def test_saved_rate_is_never_overwritten() -> None:
    make_rate("USD", SATURDAY, "80.0000")
    changed_rate = ParsedRate(currency="USD", date=SATURDAY, nominal=1, value=Decimal("83.3782"))

    saved_count = services.save_rates([changed_rate])

    assert saved_count == 0
    assert ExchangeRate.objects.get(currency="USD", date=SATURDAY).value == Decimal("80.0000")


def test_empty_database_gets_only_todays_rates() -> None:
    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        saved_count = services.load_missing_rates(today=SUNDAY)

    assert fetch.call_args_list == [mock.call(SUNDAY)]
    assert saved_count == 54
    assert count_rates(SATURDAY) == 54


def test_missing_days_are_loaded_up_to_today() -> None:
    make_rate("USD", THURSDAY, "82.5000")

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        saved_count = services.load_missing_rates(today=SUNDAY)

    assert fetch.call_args_list == [mock.call(FRIDAY), mock.call(SATURDAY), mock.call(SUNDAY)]
    assert saved_count == 54 + 54
    assert count_rates(FRIDAY) == 54
    assert count_rates(SATURDAY) == 54


def test_nothing_is_requested_when_rates_are_up_to_date() -> None:
    make_rate("USD", SATURDAY, "83.3782")

    with mock.patch.object(services.cbr_client, "fetch_daily_rates") as fetch:
        saved_count = services.load_missing_rates(today=SATURDAY)

    fetch.assert_not_called()
    assert saved_count == 0


def test_bank_failure_keeps_the_days_loaded_before_it() -> None:
    make_rate("USD", THURSDAY, "82.5000")
    responses = [read_daily_fixture(FRIDAY_RESPONSE), RateSourceError("Банк России не ответил")]

    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=responses),
        pytest.raises(RateSourceError),
    ):
        services.load_missing_rates(today=SUNDAY)

    assert count_rates(FRIDAY) == 54
    assert count_rates(SATURDAY) == 0
    assert ExchangeRate.objects.get(currency="USD", date=THURSDAY).value == Decimal("82.5000")


def test_unexpected_answer_writes_nothing() -> None:
    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=RateFormatError("Неожиданный курс")),
        pytest.raises(RateFormatError),
    ):
        services.load_missing_rates(today=SUNDAY)

    assert not ExchangeRate.objects.exists()


def test_stop_request_ends_loading_between_days() -> None:
    make_rate("USD", THURSDAY, "82.5000")
    stop_answers = iter([False, True])

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        services.load_missing_rates(today=SUNDAY, should_stop=lambda: next(stop_answers))

    assert fetch.call_args_list == [mock.call(FRIDAY)]


def test_history_is_loaded_for_chosen_currencies() -> None:
    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", return_value=read_daily_fixture(SATURDAY_RESPONSE)),
        mock.patch.object(services.cbr_client, "fetch_rate_history", return_value=read_usd_history()) as fetch_history,
    ):
        saved_count = services.load_rate_history(date(2026, 9, 1), SUNDAY, {"USD"})

    usd_dates = ExchangeRate.objects.filter(currency="USD").values_list("date", flat=True)

    assert fetch_history.call_args_list == [mock.call("USD", "R01235", date(2026, 9, 1), SUNDAY)]
    # Субботний курс доллара пришёл и в курсах на день, и в истории, но сохранён один раз
    assert saved_count == 54 + 68
    assert len(usd_dates) == 69


def test_history_of_unknown_currency_is_refused() -> None:
    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", return_value=read_daily_fixture(SATURDAY_RESPONSE)),
        mock.patch.object(services.cbr_client, "fetch_rate_history") as fetch_history,
        pytest.raises(services.UnknownCurrencyError) as error_info,
    ):
        services.load_rate_history(date(2026, 9, 1), SUNDAY, {"USD", "XYZ"})

    fetch_history.assert_not_called()
    assert error_info.value.currencies == ["XYZ"]
    assert not ExchangeRate.objects.exists()
