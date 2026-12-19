from datetime import date

import pytest

from app.domain.odometer import (
    OdometerRuleError,
    ReadingPoint,
    find_neighbors,
    validate_odometer_value,
)

TODAY = date(2026, 6, 15)


def point(id_: int, day: int, km: int) -> ReadingPoint:
    return ReadingPoint(id=id_, reading_date=date(2026, 6, day), value_km=km)


def validate(value: int, day: int, prev=None, next_=None, history_start=None):
    return validate_odometer_value(
        value_km=value,
        reading_date=date(2026, 6, day),
        today=TODAY,
        history_start=history_start,
        previous=prev,
        following=next_,
    )


def test_new_reading_goes_after_existing_same_date_readings():
    readings = [point(1, 1, 1000), point(2, 5, 1500), point(3, 5, 1600), point(4, 10, 2000)]
    prev, next_ = find_neighbors(readings, date(2026, 6, 5), reading_id=None)
    assert prev.id == 3
    assert next_.id == 4


def test_existing_reading_neighbors_exclude_itself():
    readings = [point(1, 1, 1000), point(2, 5, 1500), point(3, 5, 1600), point(4, 10, 2000)]
    prev, next_ = find_neighbors(readings, date(2026, 6, 5), reading_id=2, exclude_id=2)
    assert prev.id == 1
    assert next_.id == 3


def test_new_earliest_reading_has_no_previous():
    readings = [point(2, 5, 1500)]
    prev, next_ = find_neighbors(readings, date(2026, 6, 1), reading_id=None)
    assert prev is None
    assert next_.id == 2


def test_valid_reading_between_neighbors_has_no_warnings():
    warnings = validate(1600, 10, prev=point(1, 1, 1500), next_=point(2, 20, 1700))
    assert warnings == []


def test_negative_value_rejected():
    with pytest.raises(OdometerRuleError) as exc:
        validate(-1, 10)
    assert exc.value.code == "odometer_out_of_range"


def test_value_above_maximum_rejected():
    with pytest.raises(OdometerRuleError) as exc:
        validate(3_000_001, 10)
    assert exc.value.code == "odometer_out_of_range"


def test_future_date_rejected():
    with pytest.raises(OdometerRuleError) as exc:
        validate(1000, 16)
    assert exc.value.code == "odometer_future_date"


def test_date_before_history_start_rejected():
    with pytest.raises(OdometerRuleError) as exc:
        validate(1000, 1, history_start=date(2026, 6, 2))
    assert exc.value.code == "odometer_before_history_start"


def test_value_below_previous_rejected_with_context():
    with pytest.raises(OdometerRuleError) as exc:
        validate(1400, 10, prev=point(1, 5, 1500))
    assert exc.value.code == "odometer_below_previous"
    assert exc.value.details["previous_value_km"] == 1500


def test_value_above_next_rejected_for_backdated_insert():
    with pytest.raises(OdometerRuleError) as exc:
        validate(1800, 10, prev=point(1, 5, 1500), next_=point(2, 20, 1700))
    assert exc.value.code == "odometer_above_next"
    assert exc.value.details["next_value_km"] == 1700


def test_equal_values_are_allowed():
    warnings = validate(1500, 5, prev=point(1, 5, 1500), next_=point(2, 20, 1700))
    assert warnings == []


def test_large_jump_requires_confirmation():
    warnings = validate(8000, 10, prev=point(1, 1, 1500))
    assert [w.code for w in warnings] == ["large_jump"]
    assert "6 500 км" in warnings[0].message
    assert "Проверьте, нет ли лишнего нуля" in warnings[0].message


def test_error_messages_keep_punctuation_and_thousands_separator():
    with pytest.raises(OdometerRuleError) as exc:
        validate(9_000, 10, prev=point(1, 5, 12_500))
    assert exc.value.message == (
        "Пробег не может быть меньше предыдущего показания "
        "(12 500 км от 05.06.2026)"
    )


def test_high_daily_rate_requires_confirmation():
    # 4 500 km over 5 days = 900 km/day: above the 800 km/day threshold,
    # while the total jump is below the 5 000 km "large jump" threshold.
    warnings = validate(6000, 6, prev=point(1, 1, 1500))
    assert [w.code for w in warnings] == ["high_daily_rate"]


def test_normal_trip_has_no_warning():
    warnings = validate(2500, 3, prev=point(1, 1, 1500))
    assert warnings == []
