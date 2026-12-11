from datetime import date
from decimal import Decimal
from pathlib import Path

from currencies import cbr_client
from currencies.models import ExchangeRate

FIXTURES = Path(__file__).parent / "fixtures"
FRIDAY = date(2026, 12, 4)
SATURDAY = date(2026, 12, 5)
SUNDAY = date(2026, 12, 6)
FRIDAY_RESPONSE = "daily_2026-12-04.xml"
SATURDAY_RESPONSE = "daily_2026-12-05.xml"
USD_HISTORY_RESPONSE = "history_usd_2026-09-01_2026-12-06.xml"


def read_daily_fixture(name: str) -> cbr_client.DailyRates:
    content = (FIXTURES / name).read_bytes()

    return cbr_client.parse_daily_rates(content)


def answer_like_the_bank(on_date: date) -> cbr_client.DailyRates:
    # Так Банк России отвечает в пятницу после того, как установил курсы на субботу: на пятницу и раньше пятничные курсы,
    # на субботу и любой следующий день последние, субботние
    if on_date <= FRIDAY:
        return read_daily_fixture(FRIDAY_RESPONSE)

    return read_daily_fixture(SATURDAY_RESPONSE)


def read_usd_history() -> list[cbr_client.ParsedRate]:
    content = (FIXTURES / USD_HISTORY_RESPONSE).read_bytes()

    return cbr_client.parse_rate_history(content, "USD", "R01235")


def make_rate(currency: str, rate_date: date, value: str, nominal: int = 1) -> ExchangeRate:
    return ExchangeRate.objects.create(currency=currency, date=rate_date, nominal=nominal, value=Decimal(value))
