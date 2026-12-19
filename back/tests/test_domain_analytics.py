from datetime import date

from app.domain.analytics import (
    OdometerSample,
    distance_in_period,
    month_starts,
    percent_change,
    previous_period,
)


def test_distance_uses_reading_before_period_and_last_inside():
    readings = [
        OdometerSample(date(2026, 1, 1), 10_000),
        OdometerSample(date(2026, 1, 25), 10_600),
        OdometerSample(date(2026, 2, 10), 11_000),
        OdometerSample(date(2026, 2, 20), 11_400),
    ]
    # Period 1 Feb - 28 Feb: baseline 25 Jan (10 600), end 20 Feb (11 400)
    assert distance_in_period(readings, date(2026, 2, 1), date(2026, 2, 28)) == 800


def test_distance_when_no_reading_before_period_uses_earliest_inside():
    readings = [
        OdometerSample(date(2026, 2, 5), 10_000),
        OdometerSample(date(2026, 2, 25), 10_500),
    ]
    assert distance_in_period(readings, date(2026, 2, 1), date(2026, 2, 28)) == 500


def test_distance_zero_for_single_reading_or_empty():
    readings = [OdometerSample(date(2026, 2, 5), 10_000)]
    assert distance_in_period(readings, date(2026, 2, 1), date(2026, 2, 28)) == 0
    assert distance_in_period([], date(2026, 2, 1), date(2026, 2, 28)) == 0


def test_distance_zero_when_period_after_history():
    readings = [OdometerSample(date(2026, 1, 5), 10_000)]
    assert distance_in_period(readings, date(2026, 2, 1), date(2026, 2, 28)) == 0


def test_all_time_distance_is_last_minus_first():
    readings = [
        OdometerSample(date(2026, 2, 5), 10_000),
        OdometerSample(date(2026, 2, 25), 10_500),
    ]
    assert distance_in_period(readings, None, date(2026, 3, 1)) == 500


def test_previous_period_is_equal_length_and_adjacent():
    assert previous_period(date(2026, 3, 1), date(2026, 3, 31)) == (
        date(2026, 1, 29),
        date(2026, 2, 28),
    )
    assert previous_period(date(2026, 3, 10), date(2026, 3, 10)) == (
        date(2026, 3, 9),
        date(2026, 3, 9),
    )


def test_month_starts_and_percent_change():
    assert month_starts(date(2025, 11, 15), date(2026, 2, 3)) == [
        date(2025, 11, 1),
        date(2025, 12, 1),
        date(2026, 1, 1),
        date(2026, 2, 1),
    ]
    assert month_starts(date(2026, 2, 2), date(2026, 1, 1)) == []
    assert percent_change(150.0, 100.0) == 50.0
    assert percent_change(50.0, 100.0) == -50.0
    assert percent_change(100.0, 0.0) is None
