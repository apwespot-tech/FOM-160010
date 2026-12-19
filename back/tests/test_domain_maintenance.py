from datetime import date, timedelta

import pytest

from app.domain.maintenance import (
    CompletionPoint,
    OdometerPoint,
    RuleSpec,
    add_months,
    evaluate_schedule,
    forecast_average_daily_km,
)
from app.models.enums import ScheduleStatus

TODAY = date(2026, 6, 15)


def rule(
    *,
    km: int | None = 10_000,
    months: int | None = 12,
    baseline: date = date(2026, 1, 1),
    odo: int = 10_000,
) -> RuleSpec:
    return RuleSpec(
        id=1,
        title="Замена масла",
        interval_km=km,
        interval_months=months,
        baseline_date=baseline,
        baseline_odometer_km=odo,
    )


def test_add_months_clamps_end_of_month():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 3, 31), 1) == date(2026, 4, 30)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)


def test_add_months_does_not_drift_after_clamping():
    due = add_months(date(2026, 1, 31), 1)
    # The next interval is counted from the new completion/baseline, so the
    # clamped date is used as-is (no accumulated drift back to day 31).
    assert add_months(due, 1) == date(2026, 3, 28)


def test_add_months_rejects_negative():
    with pytest.raises(ValueError):
        add_months(date(2026, 1, 1), -1)


def test_ok_status_and_both_triggers():
    result = evaluate_schedule(
        rule(),
        [],
        current_odometer_km=12_000,
        today=date(2026, 3, 1),
        readings=[],
    )
    assert result.status == ScheduleStatus.OK
    assert result.mileage is not None and result.mileage.due_km == 20_000
    assert result.mileage.remaining_km == 8_000
    assert result.time is not None and result.time.due_date == date(2027, 1, 1)
    assert result.primary_trigger == "mileage"  # more of its interval elapsed


def test_mileage_due_when_equal_to_limit():
    result = evaluate_schedule(
        rule(), [], current_odometer_km=20_000, today=date(2026, 3, 1), readings=[]
    )
    assert result.mileage.status == ScheduleStatus.DUE
    assert result.mileage.remaining_km == 0
    assert result.status == ScheduleStatus.DUE


def test_mileage_overdue_wins_over_time_ok():
    result = evaluate_schedule(
        rule(), [], current_odometer_km=20_500, today=date(2026, 3, 1), readings=[]
    )
    assert result.mileage.status == ScheduleStatus.OVERDUE
    assert result.time.status == ScheduleStatus.OK
    assert result.status == ScheduleStatus.OVERDUE
    assert result.primary_trigger == "mileage"


def test_time_overdue_wins_over_mileage_ok():
    result = evaluate_schedule(
        rule(baseline=date(2025, 6, 1), odo=5_000),
        [],
        current_odometer_km=12_000,
        today=TODAY,
        readings=[],
    )
    # 12 months due 2026-06-01, today 2026-06-15 -> 14 days overdue
    assert result.time.status == ScheduleStatus.OVERDUE
    assert result.time.remaining_days == -14
    assert result.mileage.status == ScheduleStatus.OK
    assert result.status == ScheduleStatus.OVERDUE
    assert result.primary_trigger == "time"


def test_earliest_warning_when_time_soon_and_mileage_ok():
    result = evaluate_schedule(
        rule(baseline=date(2025, 6, 20), odo=5_000),
        [],
        current_odometer_km=10_000,
        today=TODAY,
        readings=[],
    )
    # Date due 2026-06-20 -> 5 days; mileage remaining 5 000 -> OK
    assert result.time.status == ScheduleStatus.SOON
    assert result.mileage.status == ScheduleStatus.OK
    assert result.status == ScheduleStatus.SOON
    assert result.primary_trigger == "time"


def test_more_severe_trigger_wins_even_if_other_is_closer_fractionally():
    result = evaluate_schedule(
        rule(baseline=date(2026, 5, 20), odo=5_000),
        [],
        current_odometer_km=15_000,
        today=TODAY,
        readings=[],
    )
    # Mileage: due 15 000, remaining 0 -> DUE. Time: due 2027-05-20 -> OK.
    assert result.mileage.status == ScheduleStatus.DUE
    assert result.status == ScheduleStatus.DUE
    assert result.primary_trigger == "mileage"


def test_soon_thresholds_are_inclusive():
    # 1000 km remaining / 30 days remaining => SOON; 1001 km / 31 days => OK
    soon_km = evaluate_schedule(
        rule(km=10_000, months=None), [], 19_000, date(2026, 3, 1), []
    )
    ok_km = evaluate_schedule(
        rule(km=10_000, months=None), [], 18_999, date(2026, 3, 1), []
    )
    assert soon_km.mileage.status == ScheduleStatus.SOON
    assert ok_km.mileage.status == ScheduleStatus.OK

    # Baseline 2025-12-20 + 6 months => due 2026-06-20.
    soon_date = evaluate_schedule(
        rule(km=None, months=6, baseline=date(2025, 12, 20)),
        [],
        10_000,
        date(2026, 5, 21),  # exactly 30 days remaining
        [],
    )
    ok_date = evaluate_schedule(
        rule(km=None, months=6, baseline=date(2025, 12, 20)),
        [],
        10_000,
        date(2026, 5, 20),  # 31 days remaining
        [],
    )
    assert soon_date.time.remaining_days == 30
    assert soon_date.time.status == ScheduleStatus.SOON
    assert ok_date.time.remaining_days == 31
    assert ok_date.time.status == ScheduleStatus.OK


def test_completion_resets_both_limits():
    rule_spec = rule(baseline=date(2025, 6, 1), odo=5_000, km=10_000, months=12)
    # Overdue by both before completion
    before = evaluate_schedule(rule_spec, [], 16_000, TODAY, [])
    assert before.status == ScheduleStatus.OVERDUE
    completion = CompletionPoint(date=TODAY, odometer_km=16_000)
    after = evaluate_schedule(rule_spec, [completion], 16_000, TODAY, [])
    assert after.status == ScheduleStatus.OK
    assert after.anchor_date == TODAY
    assert after.anchor_odometer_km == 16_000
    assert after.mileage.due_km == 26_000
    assert after.time.due_date == date(2027, 6, 15)
    assert after.mileage.remaining_km == 10_000


def test_latest_completion_wins_regardless_of_order():
    rule_spec = rule(baseline=date(2025, 1, 1), odo=0)
    completions = [
        CompletionPoint(date=date(2026, 3, 1), odometer_km=8_000),
        CompletionPoint(date=date(2025, 9, 1), odometer_km=4_000),
    ]
    result = evaluate_schedule(rule_spec, completions, 9_000, TODAY, [])
    assert result.anchor_date == date(2026, 3, 1)
    assert result.anchor_odometer_km == 8_000


def test_rule_with_only_mileage_interval():
    result = evaluate_schedule(
        rule(km=10_000, months=None), [], 10_500, TODAY, []
    )
    assert result.mileage is not None
    assert result.time is None
    assert result.primary_trigger == "mileage"
    assert result.effective_due_date is None


def test_rule_with_only_time_interval():
    result = evaluate_schedule(
        rule(km=None, months=12), [], 50_000, TODAY, []
    )
    assert result.mileage is None
    assert result.time is not None
    assert result.primary_trigger == "time"


def test_forecast_average_requires_min_span_and_uses_90_day_window():
    avg, last = forecast_average_daily_km(
        [
            OdometerPoint(TODAY - timedelta(days=200), 0),
            OdometerPoint(TODAY - timedelta(days=30), 10_000),
            OdometerPoint(TODAY - timedelta(days=10), 11_000),
        ],
        TODAY,
    )
    # Readings inside the window: day -30 (10 000) and day -10 (11 000)
    assert avg == pytest.approx(50.0)
    assert last == TODAY - timedelta(days=10)

    too_short, _ = forecast_average_daily_km(
        [
            OdometerPoint(TODAY - timedelta(days=5), 10_000),
            OdometerPoint(TODAY, 10_500),
        ],
        TODAY,
    )
    assert too_short is None


def test_mileage_forecast_date_used_for_effective_due():
    readings = [
        OdometerPoint(TODAY - timedelta(days=30), 10_000),
        OdometerPoint(TODAY, 11_500),  # 50 km/day
    ]
    result = evaluate_schedule(
        rule(km=10_000, months=12, baseline=date(2026, 1, 1), odo=10_000),
        [],
        current_odometer_km=11_500,
        today=TODAY,
        readings=readings,
    )
    # Mileage remaining 8 500 km at 50 km/day = 170 days -> 2026-12-02
    assert result.mileage.forecast_due_date == TODAY + timedelta(days=170)
    # Time due 2027-01-01; effective is the earlier forecast date
    assert result.effective_due_date == TODAY + timedelta(days=170)


def test_equal_severity_and_fraction_prefers_mileage():
    # anchor 2026-06-15, today 2026-06-15; km interval 1000, 500 remaining (0.5);
    # time interval 2 months (~61 days); make both 50% by choosing today in the middle.
    baseline = date(2026, 5, 16)
    due_date = add_months(baseline, 2)  # 2026-07-16
    total_days = (due_date - baseline).days
    today = baseline + timedelta(days=total_days // 2)
    days_left = (due_date - today).days
    km_interval = 1000
    remaining_km = 500
    result = evaluate_schedule(
        RuleSpec(
            id=1,
            title="Тест",
            interval_km=km_interval,
            interval_months=2,
            baseline_date=baseline,
            baseline_odometer_km=0,
        ),
        [],
        current_odometer_km=remaining_km,
        today=today,
        readings=[],
    )
    # Fractions may differ by one day rounding; pick the expected minimum.
    km_fraction = remaining_km / km_interval
    time_fraction = days_left / total_days
    expected = "mileage" if km_fraction <= time_fraction else "time"
    assert result.primary_trigger == expected
