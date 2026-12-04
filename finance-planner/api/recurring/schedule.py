import calendar
from datetime import date, timedelta

from ledger.models import RuleFrequency

DAYS_PER_WEEK = 7
MONTHS_PER_YEAR = 12


def build_monthly_date(year: int, month: int, day: int) -> date:
    # Правило на 29, 30 или 31 число в коротком месяце срабатывает в последний день месяца
    last_day = calendar.monthrange(year, month)[1]

    return date(year, month, min(day, last_day))


def find_first_plan_date(frequency: str, day: int, earliest: date) -> date:
    # Первая плановая дата не раньше earliest. День недели считается от понедельника: 1 значит понедельник, как в isoweekday
    if frequency == RuleFrequency.WEEKLY:
        days_ahead = (day - earliest.isoweekday()) % DAYS_PER_WEEK

        return earliest + timedelta(days=days_ahead)

    candidate = build_monthly_date(earliest.year, earliest.month, day)

    if candidate >= earliest:
        return candidate

    if earliest.month == MONTHS_PER_YEAR:
        return build_monthly_date(earliest.year + 1, 1, day)

    return build_monthly_date(earliest.year, earliest.month + 1, day)


def find_next_plan_date(frequency: str, day: int, current: date) -> date:
    return find_first_plan_date(frequency, day, current + timedelta(days=1))
