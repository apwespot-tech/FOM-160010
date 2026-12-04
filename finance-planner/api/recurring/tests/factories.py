from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, UTC
from decimal import Decimal
from unittest import mock

from ledger.models import Account, Category, Operation, RecurringRule

# Полдень в Екатеринбурге приходится на 07:00 UTC того же дня
NOON_IN_YEKATERINBURG_HOUR_UTC = 7


def at_noon(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, NOON_IN_YEKATERINBURG_HOUR_UTC, tzinfo=UTC)


@contextmanager
def frozen_at(moment: datetime) -> Iterator[None]:
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


def make_rule(account: Account, category: Category, **values: object) -> RecurringRule:
    rule_values = {
        "name": "Аренда",
        "amount": Decimal("35000.00"),
        "frequency": "monthly",
        "day": 5,
        "start_date": date(2026, 1, 1),
        "next_date": date(2026, 12, 5),
    }

    return RecurringRule.objects.create(user=account.user, account=account, category=category, **(rule_values | values))


def read_planned_dates(rule: RecurringRule) -> list[date]:
    planned_dates = Operation.objects.filter(recurring_rule=rule).order_by("planned_date").values_list("planned_date", flat=True)

    return list(planned_dates)
