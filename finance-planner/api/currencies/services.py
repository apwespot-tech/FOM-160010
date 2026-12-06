from collections.abc import Callable
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from currencies import cbr_client
from currencies.cbr_client import ParsedRate
from currencies.models import ExchangeRate

ONE_DAY = timedelta(days=1)


class UnknownCurrencyError(Exception):
    def __init__(self, currencies: list[str]) -> None:
        super().__init__(currencies)
        self.currencies = currencies


def save_rates(rates: list[ParsedRate]) -> int:
    # Строки курсов только добавляются: сохранённая пара «валюта и дата» не перезаписывается, даже если источник прислал
    # другое значение, иначе операции, которые уже ссылаются на курс, задним числом поменяли бы сумму в рублях
    rate_dates = {rate.date for rate in rates}
    rate_currencies = {rate.currency for rate in rates}
    existing_rates = ExchangeRate.objects.filter(date__in=rate_dates, currency__in=rate_currencies)
    existing_keys = set(existing_rates.values_list("currency", "date"))

    new_rates = [
        ExchangeRate(currency=rate.currency, date=rate.date, nominal=rate.nominal, value=rate.value)
        for rate in rates
        if (rate.currency, rate.date) not in existing_keys
    ]

    # Сеть и разбор остались до транзакции: в ней только запись готовых строк, и соединение с базой не ждёт ответа источника.
    # ignore_conflicts страхует от параллельной загрузки тех же курсов
    with transaction.atomic():
        ExchangeRate.objects.bulk_create(new_rates, ignore_conflicts=True)

    return len(new_rates)


def load_daily_rates(on_date: date) -> int:
    daily_rates = cbr_client.fetch_daily_rates(on_date)

    return save_rates(daily_rates.rates)


def find_first_missing_date(today: date) -> date:
    last_saved_date = ExchangeRate.objects.aggregate(last_date=Max("date"))["last_date"]

    # В пустую базу ложатся только сегодняшние курсы, историю за прошлые месяцы загружает команда по двум датам
    if last_saved_date is None:
        return today

    return last_saved_date + ONE_DAY


def load_missing_rates(today: date | None = None, should_stop: Callable[[], bool] | None = None) -> int:
    # Загрузка добирает каждый день от последней сохранённой даты до сегодняшней, поэтому после простоя пропущенные курсы
    # восстанавливаются. На выходной Банк России отдаёт субботние курсы, и уже сохранённые строки просто пропускаются
    load_until = today if today is not None else timezone.localdate()
    request_date = find_first_missing_date(load_until)
    saved_count = 0

    while request_date <= load_until:
        # Остановка проверяется между днями: каждый день пишется своей транзакцией, и прерванная загрузка ничего не портит
        if should_stop is not None and should_stop():
            break

        saved_count += load_daily_rates(request_date)
        request_date += ONE_DAY

    return saved_count


def load_rate_history(date_from: date, date_to: date, currencies: set[str] | None = None) -> int:
    # Список валют и их внутренние коды Банка России берутся из курсов на конец периода, затем история грузится по одной валюте
    latest_rates = cbr_client.fetch_daily_rates(date_to)
    unknown_currencies = sorted((currencies or set()) - set(latest_rates.currency_ids))

    if unknown_currencies:
        raise UnknownCurrencyError(unknown_currencies)

    saved_count = save_rates(latest_rates.rates)

    for currency, currency_id in sorted(latest_rates.currency_ids.items()):
        if currencies is not None and currency not in currencies:
            continue

        history = cbr_client.fetch_rate_history(currency, currency_id, date_from, date_to)
        saved_count += save_rates(history)

    return saved_count
