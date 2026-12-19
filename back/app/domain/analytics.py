"""Small pure helpers used by dashboard aggregations."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class OdometerSample:
    date: date
    odometer_km: int


def distance_in_period(
    readings: list[OdometerSample],
    from_date: date | None,
    to_date: date,
) -> int:
    """Distance driven inside [from_date, to_date].

    The end point is the latest reading on/before ``to_date``. The start point
    is the latest reading strictly before ``from_date``; if there is none, the
    earliest reading inside the period is used. With ``from_date=None`` the
    earliest reading overall is the start point. Distances are never negative.
    """
    ordered = sorted(readings, key=lambda r: r.date)
    if not ordered:
        return 0
    upto = [r for r in ordered if r.date <= to_date]
    if not upto:
        return 0
    end = upto[-1]

    if from_date is None:
        start = ordered[0]
    else:
        before = [r for r in ordered if r.date < from_date]
        inside = [r for r in upto if r.date >= from_date]
        if before:
            start = before[-1]
        elif inside:
            start = inside[0]
        else:
            return 0
    return max(0, end.odometer_km - start.odometer_km)


def month_starts(start: date, end: date) -> list[date]:
    """First day of every month touched by [start, end], inclusive."""
    if start > end:
        return []
    months: list[date] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(date(year, month, 1))
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1
    return months


def previous_period(from_date: date, to_date: date) -> tuple[date, date]:
    days = (to_date - from_date).days + 1
    previous_to = from_date.fromordinal(from_date.toordinal() - 1)
    previous_from = date.fromordinal(previous_to.toordinal() - days + 1)
    return previous_from, previous_to


def percent_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)
