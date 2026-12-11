from dataclasses import replace
from datetime import date, datetime, UTC
from decimal import Decimal
from unittest import mock

import pytest

from currencies import services
from currencies.cbr_client import DailyRates, ParsedRate, RateFormatError, RateSourceError
from currencies.models import DailyRatesCheck, ExchangeRate
from currencies.tests.factories import (
    answer_like_the_bank,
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
MONDAY = date(2026, 12, 7)
TUESDAY = date(2026, 12, 8)
# 16:00 в Москве: банк уже установил курсы на субботу. Самое позднее «сегодня» среди поясов уже суббота
FRIDAY_AFTERNOON = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
# 15:00 в Москве: воскресенье наступило везде, а самое позднее «сегодня» уже понедельник
SUNDAY_AFTERNOON = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
# 17:00 понедельника в Москве: банк уже установил курсы на вторник
MONDAY_AFTERNOON = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)


def answer_with_tuesday_rates(on_date: date) -> DailyRates:
    # Так банк отвечает в понедельник днём: на понедельник действуют субботние курсы, а на вторник уже установлены свои
    saturday_rates = read_daily_fixture(SATURDAY_RESPONSE)

    if on_date < TUESDAY:
        return saturday_rates

    tuesday_rates = [replace(rate, date=TUESDAY) for rate in saturday_rates.rates]

    return DailyRates(date=TUESDAY, rates=tuesday_rates, currency_ids=saturday_rates.currency_ids)


def answer_before_saturday_rates(on_date: date) -> DailyRates:
    # Так банк отвечает в пятницу до того, как установил курсы на субботу: на любой день последние, пятничные
    return read_daily_fixture(FRIDAY_RESPONSE)


def count_rates(rate_date: date) -> int:
    return ExchangeRate.objects.filter(date=rate_date).count()


def mark_checked(*checked_dates: date) -> None:
    DailyRatesCheck.objects.bulk_create([DailyRatesCheck(date=checked_date) for checked_date in checked_dates])


def read_checked_dates() -> list[date]:
    return list(DailyRatesCheck.objects.order_by("date").values_list("date", flat=True))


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


def test_empty_database_starts_from_the_earliest_today() -> None:
    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        saved_count = services.load_missing_rates(now=SUNDAY_AFTERNOON)

    # Воскресенье в Москве ещё идёт, поэтому без своих курсов оно остаётся открытым, а понедельник тем более
    assert fetch.call_args_list == [mock.call(SUNDAY), mock.call(MONDAY)]
    assert saved_count == 54
    assert count_rates(SATURDAY) == 54
    assert read_checked_dates() == []


def test_missing_days_are_loaded_up_to_the_latest_today() -> None:
    mark_checked(THURSDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        saved_count = services.load_missing_rates(now=SUNDAY_AFTERNOON)

    assert fetch.call_args_list == [mock.call(FRIDAY), mock.call(SATURDAY), mock.call(SUNDAY), mock.call(MONDAY)]
    assert saved_count == 54 + 54
    assert count_rates(FRIDAY) == 54
    assert count_rates(SATURDAY) == 54
    assert read_checked_dates() == [THURSDAY, FRIDAY, SATURDAY]


def test_rates_for_tomorrow_are_loaded_once_the_bank_sets_them() -> None:
    # В пятницу днём банк уже установил курсы на субботу: операции субботы, в том числе операции правил сразу после
    # полуночи владельца, найдут их загруженными
    mark_checked(THURSDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        services.load_missing_rates(now=FRIDAY_AFTERNOON)

    assert fetch.call_args_list == [mock.call(FRIDAY), mock.call(SATURDAY)]
    assert count_rates(SATURDAY) == 54
    assert read_checked_dates() == [THURSDAY, FRIDAY, SATURDAY]


def test_day_without_its_rates_is_asked_again_later() -> None:
    mark_checked(THURSDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_before_saturday_rates):
        services.load_missing_rates(now=FRIDAY_AFTERNOON)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        services.load_missing_rates(now=FRIDAY_AFTERNOON)

    assert fetch.call_args_list == [mock.call(SATURDAY)]
    assert count_rates(SATURDAY) == 54
    assert read_checked_dates() == [THURSDAY, FRIDAY, SATURDAY]


@pytest.mark.parametrize(
    ("now", "expected_checked_dates"),
    [
        (datetime(2026, 12, 6, 20, 59, tzinfo=UTC), [SATURDAY]),
        (datetime(2026, 12, 6, 21, 0, tzinfo=UTC), [SATURDAY, SUNDAY]),
    ],
    ids=["sunday-in-moscow", "monday-in-moscow"],
)
def test_day_without_its_rates_closes_when_it_ends_in_moscow(now: datetime, expected_checked_dates: list[date]) -> None:
    mark_checked(SATURDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank):
        services.load_missing_rates(now=now)

    assert read_checked_dates() == expected_checked_dates


def test_rates_for_tomorrow_are_saved_while_today_is_open() -> None:
    # Понедельник без своих курсов закроется только в полночь, а курс на вторник нужен правилам уже после неё
    mark_checked(SUNDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_with_tuesday_rates) as fetch:
        services.load_missing_rates(now=MONDAY_AFTERNOON)

    assert fetch.call_args_list == [mock.call(MONDAY), mock.call(TUESDAY)]
    assert count_rates(TUESDAY) == 54
    assert read_checked_dates() == [SUNDAY]


@pytest.mark.parametrize(
    ("now", "expected_requests"),
    [
        (datetime(2026, 12, 4, 9, 59, tzinfo=UTC), [FRIDAY]),
        (datetime(2026, 12, 4, 10, 0, tzinfo=UTC), [FRIDAY, SATURDAY]),
    ],
    ids=["before-saturday-starts-anywhere", "saturday-in-utc-plus-14"],
)
def test_loading_reaches_the_latest_today(now: datetime, expected_requests: list[date]) -> None:
    mark_checked(THURSDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        services.load_missing_rates(now=now)

    assert fetch.call_args_list == [mock.call(request_date) for request_date in expected_requests]


def test_nothing_is_requested_when_every_day_is_checked() -> None:
    mark_checked(SATURDAY, SUNDAY, MONDAY)

    with mock.patch.object(services.cbr_client, "fetch_daily_rates") as fetch:
        saved_count = services.load_missing_rates(now=SUNDAY_AFTERNOON)

    fetch.assert_not_called()
    assert saved_count == 0


def test_rates_of_one_currency_do_not_hide_missing_days() -> None:
    # Демонстрационные данные и история одной валюты пишут курсы без отметок, поэтому дни остальных валют всё равно догружаются
    mark_checked(THURSDAY)
    make_rate("USD", SATURDAY, "83.3782")

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank):
        saved_count = services.load_missing_rates(now=SUNDAY_AFTERNOON)

    assert saved_count == 54 + 53
    assert ExchangeRate.objects.filter(currency="EUR", date__in=[FRIDAY, SATURDAY]).count() == 2


def test_bank_failure_keeps_the_days_loaded_before_it() -> None:
    mark_checked(THURSDAY)
    make_rate("USD", THURSDAY, "82.5000")
    responses = [read_daily_fixture(FRIDAY_RESPONSE), RateSourceError("Банк России не ответил")]

    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=responses),
        pytest.raises(RateSourceError),
    ):
        services.load_missing_rates(now=SUNDAY_AFTERNOON)

    assert count_rates(FRIDAY) == 54
    assert count_rates(SATURDAY) == 0
    assert read_checked_dates() == [THURSDAY, FRIDAY]
    assert ExchangeRate.objects.get(currency="USD", date=THURSDAY).value == Decimal("82.5000")


def test_unexpected_answer_writes_nothing() -> None:
    with (
        mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=RateFormatError("Неожиданный курс")),
        pytest.raises(RateFormatError),
    ):
        services.load_missing_rates(now=SUNDAY_AFTERNOON)

    assert not ExchangeRate.objects.exists()
    assert not DailyRatesCheck.objects.exists()


def test_stop_request_ends_loading_between_days() -> None:
    mark_checked(THURSDAY)
    stop_answers = iter([False, True])

    with mock.patch.object(services.cbr_client, "fetch_daily_rates", side_effect=answer_like_the_bank) as fetch:
        services.load_missing_rates(should_stop=lambda: next(stop_answers), now=SUNDAY_AFTERNOON)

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
