"""Pure odometer validation rules.

Key assumptions:
* readings are ordered by (reading_date, id); an existing reading keeps its id
  when corrected, a new reading is placed after all readings of the same date;
* hard errors reject impossible input, soft warnings require explicit
  confirmation from the user.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

MAX_ODOMETER_KM = 3_000_000
SOFT_JUMP_KM = 5_000
SOFT_DAILY_KM = 800
_NEW_READING_ID = 10**18


@dataclass(frozen=True)
class ReadingPoint:
    id: int
    reading_date: date
    value_km: int


@dataclass(frozen=True)
class OdometerWarning:
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class OdometerRuleError(ValueError):
    def __init__(
        self,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def find_neighbors(
    readings: list[ReadingPoint],
    reading_date: date,
    reading_id: int | None = None,
    exclude_id: int | None = None,
) -> tuple[ReadingPoint | None, ReadingPoint | None]:
    """Return chronological neighbors for a new/existing/edited reading.

    ``reading_id=None`` means a new reading (its future id is larger than any
    existing id, so same-date readings precede it).
    """
    key = (reading_date, _NEW_READING_ID if reading_id is None else reading_id)
    previous: ReadingPoint | None = None
    following: ReadingPoint | None = None
    for point in readings:
        if exclude_id is not None and point.id == exclude_id:
            continue
        point_key = (point.reading_date, point.id)
        if point_key < key:
            if previous is None or point_key > (previous.reading_date, previous.id):
                previous = point
        elif point_key > key:
            if following is None or point_key < (following.reading_date, following.id):
                following = point
    return previous, following


def _fmt_int(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def validate_odometer_value(
    *,
    value_km: int,
    reading_date: date,
    today: date,
    history_start: date | None,
    previous: ReadingPoint | None,
    following: ReadingPoint | None,
    max_km: int = MAX_ODOMETER_KM,
    soft_jump_km: int = SOFT_JUMP_KM,
    soft_daily_km: int = SOFT_DAILY_KM,
) -> list[OdometerWarning]:
    if value_km < 0 or value_km > max_km:
        raise OdometerRuleError(
            "odometer_out_of_range",
            f"Пробег должен быть целым числом от 0 до {_fmt_int(max_km)} км",
            {"min": 0, "max": max_km},
        )
    if reading_date > today:
        raise OdometerRuleError(
            "odometer_future_date",
            "Дата показания не может быть в будущем",
        )
    if history_start is not None and reading_date < history_start:
        raise OdometerRuleError(
            "odometer_before_history_start",
            "Дата показания не может быть раньше начала истории автомобиля "
            f"({history_start:%d.%m.%Y})",
            {"history_start": history_start.isoformat()},
        )
    if previous is not None and value_km < previous.value_km:
        raise OdometerRuleError(
            "odometer_below_previous",
            "Пробег не может быть меньше предыдущего показания "
            f"({_fmt_int(previous.value_km)} км от {previous.reading_date:%d.%m.%Y})",
            {
                "previous_value_km": previous.value_km,
                "previous_date": previous.reading_date.isoformat(),
            },
        )
    if following is not None and value_km > following.value_km:
        raise OdometerRuleError(
            "odometer_above_next",
            "Пробег не может быть больше следующего показания "
            f"({_fmt_int(following.value_km)} км от {following.reading_date:%d.%m.%Y})",
            {
                "next_value_km": following.value_km,
                "next_date": following.reading_date.isoformat(),
            },
        )

    warnings: list[OdometerWarning] = []
    if previous is not None:
        delta = value_km - previous.value_km
        days = (reading_date - previous.reading_date).days
        if delta > soft_jump_km:
            warnings.append(
                OdometerWarning(
                    "large_jump",
                    f"Пробег вырос на {_fmt_int(delta)} км с предыдущего показания. "
                    "Проверьте, нет ли лишнего нуля.",
                )
            )
        elif days > 0 and delta / days > soft_daily_km:
            rate = round(delta / days)
            warnings.append(
                OdometerWarning(
                    "high_daily_rate",
                    f"Средний пробег между показаниями — {_fmt_int(rate)} км/сутки. "
                    "Это подозрительно много, подтвердите значение.",
                )
            )
    return warnings


__all__ = [
    "MAX_ODOMETER_KM",
    "OdometerRuleError",
    "OdometerWarning",
    "ReadingPoint",
    "SOFT_DAILY_KM",
    "SOFT_JUMP_KM",
    "find_neighbors",
    "validate_odometer_value",
]
