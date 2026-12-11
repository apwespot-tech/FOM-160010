from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
import pytest

from currencies.cbr_client import RateSourceError
from currencies.management.commands import load_exchange_rates
from currencies.services import UnknownCurrencyError

SEPTEMBER_FIRST = date(2026, 9, 1)
DECEMBER_SIXTH = date(2026, 12, 6)


def run_command(*arguments: str) -> str:
    output = StringIO()
    call_command("load_exchange_rates", *arguments, stdout=output)

    return output.getvalue()


def test_without_dates_missing_days_are_loaded() -> None:
    with mock.patch.object(load_exchange_rates, "load_missing_rates", return_value=54) as load_missing_rates:
        output = run_command()

    load_missing_rates.assert_called_once_with()
    assert output == "Сохранено новых курсов: 54\n"


def test_one_date_loads_rates_of_that_day() -> None:
    with mock.patch.object(load_exchange_rates, "load_daily_rates", return_value=0) as load_daily_rates:
        run_command("2026-12-06")

    load_daily_rates.assert_called_once_with(DECEMBER_SIXTH)


def test_two_dates_load_history_of_chosen_currencies() -> None:
    with mock.patch.object(load_exchange_rates, "load_rate_history", return_value=69) as load_rate_history:
        run_command("2026-09-01", "2026-12-06", "--currency", "USD", "--currency", "EUR")

    load_rate_history.assert_called_once_with(SEPTEMBER_FIRST, DECEMBER_SIXTH, {"EUR", "USD"})


@pytest.mark.parametrize(
    "arguments",
    [
        ("06.12.2026",),
        ("2026-02-30",),
        ("2026-12-06", "2026-09-01"),
        ("2026-09-01", "2026-10-01", "2026-12-06"),
        ("2026-12-06", "--currency", "USD"),
    ],
    ids=["russian-date", "missing-day", "reversed-period", "three-dates", "currency-without-period"],
)
def test_bad_arguments_stop_the_command(arguments: tuple[str, ...]) -> None:
    with mock.patch.object(load_exchange_rates, "load_daily_rates"), mock.patch.object(load_exchange_rates, "load_rate_history"):
        with pytest.raises(CommandError):
            run_command(*arguments)


def test_bank_failure_is_reported_as_command_error() -> None:
    with (
        mock.patch.object(load_exchange_rates, "load_missing_rates", side_effect=RateSourceError("Банк России не ответил")),
        pytest.raises(CommandError, match="Банк России не ответил"),
    ):
        run_command()


def test_unknown_currency_is_named() -> None:
    with (
        mock.patch.object(load_exchange_rates, "load_rate_history", side_effect=UnknownCurrencyError(["XYZ"])),
        pytest.raises(CommandError, match="XYZ"),
    ):
        run_command("2026-09-01", "2026-12-06", "--currency", "XYZ")
