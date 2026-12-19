from datetime import date
from decimal import Decimal

from app.domain.fuel import FuelPoint, analyze_consumption, calculate_segments


def fuel(
    id_: int,
    day: int,
    km: int,
    volume: str,
    cost: str,
    full: bool = True,
    month: int = 1,
) -> FuelPoint:
    return FuelPoint(
        fuel_id=id_,
        reading_id=id_,
        reading_date=date(2026, month, day),
        odometer_km=km,
        volume_l=Decimal(volume),
        total_cost=Decimal(cost),
        is_full_tank=full,
    )


def test_full_to_full_with_partial_fill():
    points = [
        fuel(1, 1, 10_000, "40", "2400"),
        fuel(2, 10, 10_300, "15", "900", full=False),
        fuel(3, 20, 10_500, "25", "1500"),
    ]
    segments = calculate_segments(points)
    assert len(segments) == 1
    segment = segments[0]
    assert segment.distance_km == 500
    assert segment.volume_l == Decimal("40.00")
    assert segment.cost == Decimal("2400.00")
    assert segment.l_per_100km == Decimal("8.00")
    assert segment.cost_per_km == Decimal("4.80")


def test_first_fill_is_baseline_and_not_counted():
    points = [fuel(1, 1, 10_000, "40", "2400"), fuel(2, 10, 10_500, "35", "2100")]
    summary = analyze_consumption(points)
    assert summary.average_l_per_100km == Decimal("7.00")
    assert summary.segment_count == 1


def test_partial_before_first_full_is_ignored():
    points = [
        fuel(1, 1, 9_700, "10", "600", full=False),
        fuel(2, 2, 10_000, "40", "2400"),
        fuel(3, 10, 10_500, "35", "2100"),
    ]
    summary = analyze_consumption(points)
    assert summary.average_l_per_100km == Decimal("7.00")
    assert summary.segment_count == 1


def test_trailing_partial_does_not_close_segment():
    points = [
        fuel(1, 1, 10_000, "40", "2400"),
        fuel(2, 10, 10_500, "35", "2100"),
        fuel(3, 15, 10_600, "10", "600", full=False),
    ]
    summary = analyze_consumption(points)
    assert summary.segment_count == 1
    assert summary.latest_l_per_100km == Decimal("7.00")


def test_weighted_average_not_arithmetic_mean():
    points = [
        fuel(1, 1, 10_000, "40", "2400"),
        fuel(2, 5, 10_250, "25", "1500"),  # 250 km, 25 l -> 10.0
        fuel(3, 10, 11_000, "52.5", "3150"),  # 750 km, 52.5 l -> 7.0
    ]
    summary = analyze_consumption(points)
    assert [s.l_per_100km for s in summary.segments] == [Decimal("10.00"), Decimal("7.00")]
    # Weighted: 77.5 / 1000 * 100 = 7.75, arithmetic mean would be 8.5
    assert summary.average_l_per_100km == Decimal("7.75")
    assert summary.latest_l_per_100km == Decimal("7.00")


def test_zero_distance_segment_is_skipped_and_closing_fill_becomes_baseline():
    points = [
        fuel(1, 1, 10_000, "40", "2400"),
        fuel(2, 1, 10_000, "20", "1200"),
        fuel(3, 10, 10_500, "35", "2100"),
    ]
    segments = calculate_segments(points)
    assert len(segments) == 1
    assert segments[0].start_fuel_id == 2
    assert segments[0].end_fuel_id == 3
    assert segments[0].l_per_100km == Decimal("7.00")


def test_half_up_rounding_of_consumption():
    # 65 l / 800 km * 100 = 8.125 -> 8.13 (half up, not banker's rounding)
    points = [
        fuel(1, 1, 10_000, "30", "1860"),
        fuel(2, 10, 10_300, "20", "1260"),
        fuel(3, 20, 10_800, "45", "2870"),
    ]
    summary = analyze_consumption(points)
    assert [s.l_per_100km for s in summary.segments] == [
        Decimal("6.67"),
        Decimal("9.00"),
    ]
    assert summary.average_l_per_100km == Decimal("8.13")


def test_no_two_full_tanks_returns_none_with_reason():
    points = [fuel(1, 1, 10_000, "40", "2400"), fuel(2, 2, 10_200, "10", "600", full=False)]
    summary = analyze_consumption(points)
    assert summary.average_l_per_100km is None
    assert summary.latest_l_per_100km is None
    assert summary.segment_count == 0
    assert summary.reason is not None


def test_empty_history_returns_none():
    summary = analyze_consumption([])
    assert summary.average_l_per_100km is None
    assert summary.reason is not None


def test_period_filter_uses_closing_fill_date():
    points = [
        fuel(1, 1, 10_000, "40", "2400"),
        fuel(2, 10, 10_500, "35", "2100"),
        fuel(3, 20, 11_000, "40", "2400"),
    ]
    only_second = analyze_consumption(points, date(2026, 1, 15), date(2026, 1, 31))
    assert only_second.segment_count == 1
    assert only_second.average_l_per_100km == Decimal("8.00")
    both = analyze_consumption(points, date(2026, 1, 1), date(2026, 1, 31))
    assert both.segment_count == 2
    assert both.average_l_per_100km == Decimal("7.50")
    outside = analyze_consumption(points, date(2026, 2, 1), date(2026, 2, 28))
    assert outside.segment_count == 0


def test_segments_are_ordered_by_date_even_if_input_unsorted():
    points = [
        fuel(2, 10, 10_500, "35", "2100"),
        fuel(1, 1, 10_000, "40", "2400"),
    ]
    segments = calculate_segments(points)
    assert len(segments) == 1
    assert segments[0].start_fuel_id == 1
