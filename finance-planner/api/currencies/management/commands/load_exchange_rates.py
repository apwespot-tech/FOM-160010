from datetime import date

from django.core.management.base import BaseCommand, CommandError, CommandParser

from currencies.cbr_client import RateFormatError, RateSourceError
from currencies.services import load_daily_rates, load_missing_rates, load_rate_history, UnknownCurrencyError
from users.schemas import DATE_PATTERN

PERIOD_DATE_COUNT = 2


def parse_command_date(text: str) -> date:
    if DATE_PATTERN.fullmatch(text) is None:
        raise CommandError(f"Дата «{text}» записывается в виде ГГГГ-ММ-ДД")

    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise CommandError(f"Даты «{text}» нет в календаре") from error


class Command(BaseCommand):
    help = "Загружает курсы Банка России: без дат догружает пропущенные дни и курсы на завтра, с одной датой берёт курсы на день, с двумя историю"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("dates", nargs="*", metavar="ДАТА", help="День или начало и конец периода в виде ГГГГ-ММ-ДД")

        parser.add_argument(
            "--currency",
            action="append",
            dest="currencies",
            metavar="КОД",
            help="Код валюты для истории за период, можно указать несколько раз. Без него грузятся все валюты",
        )

    def load(self, dates: list[date], currencies: set[str] | None) -> int:
        if not dates:
            return load_missing_rates()

        if len(dates) == 1:
            return load_daily_rates(dates[0])

        date_from, date_to = dates

        if date_from > date_to:
            raise CommandError("Начало периода позже конца")

        return load_rate_history(date_from, date_to, currencies)

    def handle(self, *args: object, **options: object) -> None:
        dates = [parse_command_date(text) for text in options["dates"]]
        requested_currencies = options["currencies"]
        currencies = set(requested_currencies) if requested_currencies else None

        if len(dates) > PERIOD_DATE_COUNT:
            raise CommandError("Нужна одна дата или две: начало и конец периода")

        if currencies is not None and len(dates) != PERIOD_DATE_COUNT:
            raise CommandError("Валюты выбираются только для истории за период")

        try:
            saved_count = self.load(dates, currencies)
        except (RateSourceError, RateFormatError) as error:
            raise CommandError(f"Курсы загружены не полностью, сохранённые до ошибки остались: {error}") from error
        except UnknownCurrencyError as error:
            currency_list = ", ".join(error.currencies)

            raise CommandError(f"Банк России не устанавливает курс валют: {currency_list}") from error

        self.stdout.write(f"Сохранено новых курсов: {saved_count}")
