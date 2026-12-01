from datetime import date

MONTHS_PER_YEAR = 12
FIRST_DAY = 1


def first_day_of_month(day: date) -> date:
    return day.replace(day=FIRST_DAY)


def next_month_start(month_start: date) -> date:
    if month_start.month == MONTHS_PER_YEAR:
        return date(month_start.year + 1, 1, FIRST_DAY)

    return date(month_start.year, month_start.month + 1, FIRST_DAY)


def count_months_between(start_day: date, end_day: date) -> int:
    # Разница в календарных месяцах: с 30 ноября по 1 декабря это один месяц, хотя прошёл один день
    year_difference = end_day.year - start_day.year

    return year_difference * MONTHS_PER_YEAR + end_day.month - start_day.month
