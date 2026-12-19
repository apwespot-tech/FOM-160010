"""Maintenance schedule: two independent limits, the earliest one wins.

* the anchor is the latest known completion (or the rule baseline) compared by
  (date, odometer);
* mileage due = anchor odometer + interval_km;
* time due = anchor date + interval_months (calendar months, end-of-month clamp);
* status is the most severe status across both limits;
* "soon" thresholds are 30 days and 1 000 km by default;
* a mileage due date is forecast from average daily mileage over the last 90
  days, when at least 7 days of readings are available; the forecast is only
  used for ordering/display and never replaces the two actual limits.
"""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from app.models.enums import STATUS_SEVERITY, ScheduleStatus

WARNING_DAYS = 30
WARNING_KM = 1_000
FORECAST_WINDOW_DAYS = 90
FORECAST_MIN_SPAN_DAYS = 7


@dataclass(frozen=True)
class RuleSpec:
    id: int
    title: str
    interval_km: int | None
    interval_months: int | None
    baseline_date: date
    baseline_odometer_km: int


@dataclass(frozen=True)
class CompletionPoint:
    date: date
    odometer_km: int


@dataclass(frozen=True)
class OdometerPoint:
    date: date
    odometer_km: int


@dataclass(frozen=True)
class MileageTrigger:
    due_km: int
    remaining_km: int
    progress_percent: float
    status: ScheduleStatus
    forecast_due_date: date | None


@dataclass(frozen=True)
class TimeTrigger:
    due_date: date
    remaining_days: int
    progress_percent: float
    status: ScheduleStatus


@dataclass(frozen=True)
class ScheduleEvaluation:
    anchor_date: date
    anchor_odometer_km: int
    mileage: MileageTrigger | None
    time: TimeTrigger | None
    status: ScheduleStatus
    primary_trigger: Literal["mileage", "time"] | None
    effective_due_date: date | None
    progress_percent: float
    min_remaining_fraction: float


def add_months(start: date, months: int) -> date:
    """Add calendar months; 31 Jan + 1 month -> 28/29 Feb (no drift)."""
    if months < 0:
        raise ValueError("months must be non-negative")
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def forecast_average_daily_km(
    readings: list[OdometerPoint],
    today: date,
) -> tuple[float | None, date | None]:
    """Average daily km over readings inside the trailing 90-day window."""
    window_start = today - timedelta(days=FORECAST_WINDOW_DAYS)
    scoped = sorted(
        (r for r in readings if window_start <= r.date <= today),
        key=lambda r: r.date,
    )
    if len(scoped) < 2:
        return None, None
    first, last = scoped[0], scoped[-1]
    span = (last.date - first.date).days
    distance = last.odometer_km - first.odometer_km
    if span < FORECAST_MIN_SPAN_DAYS or distance <= 0:
        return None, None
    return distance / span, last.date


def _round1(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def evaluate_schedule(
    rule: RuleSpec,
    completions: list[CompletionPoint],
    current_odometer_km: int,
    today: date,
    readings: list[OdometerPoint],
    *,
    warning_days: int = WARNING_DAYS,
    warning_km: int = WARNING_KM,
) -> ScheduleEvaluation:
    anchors = [(rule.baseline_date, rule.baseline_odometer_km)]
    anchors.extend((c.date, c.odometer_km) for c in completions)
    anchor_date, anchor_odometer = max(anchors, key=lambda a: (a[0], a[1]))

    mileage: MileageTrigger | None = None
    time_trigger: TimeTrigger | None = None

    avg_daily, last_reading_date = forecast_average_daily_km(readings, today)

    if rule.interval_km is not None:
        due_km = anchor_odometer + rule.interval_km
        remaining_km = due_km - current_odometer_km
        if remaining_km < 0:
            status = ScheduleStatus.OVERDUE
        elif remaining_km == 0:
            status = ScheduleStatus.DUE
        elif remaining_km <= warning_km:
            status = ScheduleStatus.SOON
        else:
            status = ScheduleStatus.OK

        forecast_date: date | None = None
        if avg_daily is not None and avg_daily > 0 and last_reading_date is not None:
            if remaining_km <= 0:
                forecast_date = last_reading_date
            else:
                days_needed = math.ceil(remaining_km / avg_daily)
                forecast_date = last_reading_date + timedelta(days=days_needed)

        progress = (1 - remaining_km / rule.interval_km) * 100
        mileage = MileageTrigger(
            due_km=due_km,
            remaining_km=remaining_km,
            progress_percent=_round1(max(0.0, progress)),
            status=status,
            forecast_due_date=forecast_date,
        )

    if rule.interval_months is not None:
        due_date = add_months(anchor_date, rule.interval_months)
        remaining_days = (due_date - today).days
        if remaining_days < 0:
            time_status = ScheduleStatus.OVERDUE
        elif remaining_days == 0:
            time_status = ScheduleStatus.DUE
        elif remaining_days <= warning_days:
            time_status = ScheduleStatus.SOON
        else:
            time_status = ScheduleStatus.OK

        total_days = max((due_date - anchor_date).days, 1)
        elapsed_days = (today - anchor_date).days
        time_progress = max(0.0, elapsed_days / total_days * 100)
        time_trigger = TimeTrigger(
            due_date=due_date,
            remaining_days=remaining_days,
            progress_percent=_round1(time_progress),
            status=time_status,
        )

    candidates: list[tuple[Literal["mileage", "time"], ScheduleStatus, float, float]] = []
    if mileage is not None:
        candidates.append(
            (
                "mileage",
                mileage.status,
                mileage.remaining_km / rule.interval_km,  # type: ignore[operator]
                float(mileage.progress_percent),
            )
        )
    if time_trigger is not None and rule.interval_months is not None:
        total_days = max((time_trigger.due_date - anchor_date).days, 1)
        candidates.append(
            (
                "time",
                time_trigger.status,
                time_trigger.remaining_days / total_days,
                float(time_trigger.progress_percent),
            )
        )

    if not candidates:
        return ScheduleEvaluation(
            anchor_date=anchor_date,
            anchor_odometer_km=anchor_odometer,
            mileage=mileage,
            time=time_trigger,
            status=ScheduleStatus.OK,
            primary_trigger=None,
            effective_due_date=None,
            progress_percent=0.0,
            min_remaining_fraction=1.0,
        )

    # The most severe status wins; on equal severity the smaller remaining
    # fraction of its interval is more urgent. Mileage wins an exact tie.
    primary = min(
        candidates,
        key=lambda c: (STATUS_SEVERITY[c[1]], c[2], 0 if c[0] == "mileage" else 1),
    )
    worst_status = primary[1]
    min_fraction = min(c[2] for c in candidates)
    progress = max(c[3] for c in candidates)

    effective_candidates: list[date] = []
    if time_trigger is not None:
        effective_candidates.append(time_trigger.due_date)
    if mileage is not None and mileage.forecast_due_date is not None:
        effective_candidates.append(mileage.forecast_due_date)
    effective_due_date = min(effective_candidates) if effective_candidates else None

    return ScheduleEvaluation(
        anchor_date=anchor_date,
        anchor_odometer_km=anchor_odometer,
        mileage=mileage,
        time=time_trigger,
        status=worst_status,
        primary_trigger=primary[0],
        effective_due_date=effective_due_date,
        progress_percent=_round1(progress),
        min_remaining_fraction=min_fraction,
    )
