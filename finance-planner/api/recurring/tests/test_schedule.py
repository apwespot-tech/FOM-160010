import calendar
from datetime import date, timedelta

from hypothesis import given, strategies

from recurring.schedule import find_first_plan_date, find_next_plan_date

DAYS_PER_WEEK = 7
# Плановая дата по месяцу приходится на этот месяц или на следующий, поэтому до неё не больше 31 дня
MAX_MONTHLY_GAP_DAYS = 31
EARLIEST_GENERATED_DATE = date(2000, 1, 1)
LATEST_GENERATED_DATE = date(2099, 12, 31)
GENERATED_DATES = strategies.dates(min_value=EARLIEST_GENERATED_DATE, max_value=LATEST_GENERATED_DATE)


def test_monthly_rule_on_31st_falls_on_last_day_of_short_months() -> None:
    assert find_first_plan_date("monthly", 31, date(2026, 11, 2)) == date(2026, 11, 30)
    assert find_next_plan_date("monthly", 31, date(2026, 11, 30)) == date(2026, 12, 31)
    assert find_next_plan_date("monthly", 31, date(2027, 1, 31)) == date(2027, 2, 28)
    assert find_next_plan_date("monthly", 31, date(2027, 2, 28)) == date(2027, 3, 31)


def test_monthly_rule_on_29th_meets_leap_day() -> None:
    assert find_next_plan_date("monthly", 29, date(2028, 1, 29)) == date(2028, 2, 29)
    assert find_next_plan_date("monthly", 30, date(2028, 1, 30)) == date(2028, 2, 29)
    assert find_next_plan_date("monthly", 29, date(2027, 1, 29)) == date(2027, 2, 28)


def test_monthly_rule_crosses_the_year() -> None:
    assert find_first_plan_date("monthly", 5, date(2026, 12, 6)) == date(2027, 1, 5)


def test_first_plan_date_may_be_the_earliest_day_itself() -> None:
    assert find_first_plan_date("monthly", 21, date(2026, 11, 21)) == date(2026, 11, 21)
    assert find_first_plan_date("weekly", 6, date(2026, 11, 21)) == date(2026, 11, 21)


def test_weekly_rule_counts_days_from_monday() -> None:
    wednesday = date(2026, 11, 18)

    assert find_first_plan_date("weekly", 1, wednesday) == date(2026, 11, 23)
    assert find_first_plan_date("weekly", 7, wednesday) == date(2026, 11, 22)
    assert find_next_plan_date("weekly", 3, wednesday) == date(2026, 11, 25)


@given(
    day=strategies.integers(min_value=1, max_value=31),
    earliest=GENERATED_DATES,
)
def test_monthly_plan_date_keeps_its_day(day: int, earliest: date) -> None:
    plan_date = find_first_plan_date("monthly", day, earliest)
    last_day = calendar.monthrange(plan_date.year, plan_date.month)[1]

    assert earliest <= plan_date <= earliest + timedelta(days=MAX_MONTHLY_GAP_DAYS)
    assert plan_date.day == min(day, last_day)
    assert find_next_plan_date("monthly", day, plan_date) > plan_date


@given(
    day=strategies.integers(min_value=1, max_value=7),
    earliest=GENERATED_DATES,
)
def test_weekly_plan_date_keeps_its_weekday(day: int, earliest: date) -> None:
    plan_date = find_first_plan_date("weekly", day, earliest)

    assert earliest <= plan_date < earliest + timedelta(days=DAYS_PER_WEEK)
    assert plan_date.isoweekday() == day
    assert find_next_plan_date("weekly", day, plan_date) == plan_date + timedelta(days=DAYS_PER_WEEK)
