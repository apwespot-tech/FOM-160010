from collections.abc import Callable
from datetime import date, datetime, timedelta
import zoneinfo

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from currencies import cbr_client
from currencies.cbr_client import ParsedRate
from currencies.models import DailyRatesCheck, ExchangeRate
from users.models import find_earliest_today, find_latest_today

ONE_DAY = timedelta(days=1)
# Банк России устанавливает курсы по московскому календарю: курсы на день публикуются накануне, обычно во второй половине дня
MOSCOW_TIME_ZONE = zoneinfo.ZoneInfo("Europe/Moscow")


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
    # ignore_conflicts страхует от параллельной загрузки тех же курсов. Тогда счётчик может включить строки, которые
    # одновременно записала другая загрузка: он показывает, сколько строк было новыми на момент проверки
    with transaction.atomic():
        ExchangeRate.objects.bulk_create(new_rates, ignore_conflicts=True)

    return len(new_rates)


def load_daily_rates(on_date: date) -> int:
    daily_rates = cbr_client.fetch_daily_rates(on_date)

    return save_rates(daily_rates.rates)


def find_first_unchecked_date(earliest_today: date) -> date:
    last_checked_date = DailyRatesCheck.objects.aggregate(last_date=Max("date"))["last_date"]

    # Без отметок загрузка начинается с самого раннего «сегодня» среди поясов, историю за прошлые месяцы загружает команда
    if last_checked_date is None:
        return earliest_today

    return last_checked_date + ONE_DAY


def is_day_settled(request_date: date, rates_date: date, moscow_today: date) -> bool:
    # День закрыт, если пришли курсы именно на него или если он в Москве уже закончился. Во втором случае своих курсов у дня
    # не будет: на выходной и праздник действуют последние установленные курсы. Пока день идёт, он остаётся открытым,
    # и опоздавший или закэшированный ответ банка ещё успеет исправиться при следующей проверке
    return rates_date == request_date or request_date < moscow_today


def mark_day_checked(checked_date: date) -> None:
    DailyRatesCheck.objects.bulk_create([DailyRatesCheck(date=checked_date)], ignore_conflicts=True)


def load_missing_rates(should_stop: Callable[[], bool] | None = None, now: datetime | None = None) -> int:
    # Загрузка идёт от первого незакрытого дня до самого позднего «сегодня» среди поясов. Курсы на завтра банк публикует днём,
    # поэтому операции нового дня, в том числе операции правил сразу после полуночи владельца, находят уже загруженный курс.
    # Отметки о закрытых днях ставит только эта загрузка: история одной валюты и демонстрационные данные начало не сдвигают,
    # и пропущенные дни других валют догружаются
    current_time = now if now is not None else timezone.now()
    moscow_today = current_time.astimezone(MOSCOW_TIME_ZONE).date()
    earliest_today = find_earliest_today(current_time)
    load_until = find_latest_today(current_time)
    request_date = find_first_unchecked_date(earliest_today)
    saved_count = 0
    are_previous_days_settled = True

    while request_date <= load_until:
        # Остановка проверяется между днями: каждый день пишется своей транзакцией, и прерванная загрузка ничего не портит
        if should_stop is not None and should_stop():
            break

        daily_rates = cbr_client.fetch_daily_rates(request_date)
        saved_count += save_rates(daily_rates.rates)
        are_previous_days_settled = are_previous_days_settled and is_day_settled(request_date, daily_rates.date, moscow_today)

        # Отметки идут подряд: после первого открытого дня следующие не отмечаются, иначе загрузка начала бы после них
        # и к открытому дню не вернулась. Курсы следующих дней всё равно сохраняются: курс на завтра банк публикует,
        # пока сегодняшний день без своих курсов ещё открыт
        if are_previous_days_settled:
            mark_day_checked(request_date)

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
