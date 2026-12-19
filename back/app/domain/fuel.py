"""Fuel consumption based on the full-tank-to-full-tank method.

Assumptions (also returned by the API so the UI can show them):
* every fill-up is recorded; a missed fill-up distorts the result;
* only intervals between two consecutive full-tank fill-ups are used;
* partial fill-ups between full tanks are included in the next segment;
* the opening full tank is not counted, because its fuel was consumed before
  the measured distance; the closing fill-up is counted;
* the first fill-up acts as the baseline and does not produce consumption;
* average consumption is weighted by distance, not an arithmetic mean.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")

ASSUMPTIONS: list[str] = [
    "Расход считается методом «от полного бака до полного бака».",
    "Учитываются только участки между двумя последовательными заправками до полного бака.",
    "Промежуточные неполные заправки входят в объём следующего завершённого участка.",
    "Топливо начальной заправки до полного бака не входит в расход: оно задаёт базу отсчёта.",
    "Средний расход взвешен по пробегу: суммарный объём / суммарный пробег × 100.",
    "Предполагается, что все заправки внесены: пропущенная заправка искажает результат.",
]


@dataclass(frozen=True)
class FuelPoint:
    fuel_id: int
    reading_id: int
    reading_date: date
    odometer_km: int
    volume_l: Decimal
    total_cost: Decimal
    is_full_tank: bool


@dataclass(frozen=True)
class ConsumptionSegment:
    start_fuel_id: int
    end_fuel_id: int
    start_date: date
    end_date: date
    start_odometer_km: int
    end_odometer_km: int
    distance_km: int
    volume_l: Decimal
    cost: Decimal

    @property
    def l_per_100km(self) -> Decimal:
        return (self.volume_l / Decimal(self.distance_km) * Decimal(100)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

    @property
    def cost_per_km(self) -> Decimal:
        return (self.cost / Decimal(self.distance_km)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )


@dataclass(frozen=True)
class ConsumptionSummary:
    average_l_per_100km: Decimal | None
    latest_l_per_100km: Decimal | None
    average_cost_per_km: Decimal | None
    segments: list[ConsumptionSegment]
    reason: str | None

    @property
    def segment_count(self) -> int:
        return len(self.segments)


def calculate_segments(points: list[FuelPoint]) -> list[ConsumptionSegment]:
    """Build all closed full-to-full segments from the whole fill-up history."""
    ordered = sorted(points, key=lambda p: (p.reading_date, p.reading_id))
    segments: list[ConsumptionSegment] = []
    opening: FuelPoint | None = None
    pending_volume = Decimal("0")
    pending_cost = Decimal("0")

    for point in ordered:
        if opening is None:
            if point.is_full_tank:
                opening = point
            continue

        pending_volume += point.volume_l
        pending_cost += point.total_cost

        if point.is_full_tank:
            distance = point.odometer_km - opening.odometer_km
            if distance > 0:
                segments.append(
                    ConsumptionSegment(
                        start_fuel_id=opening.fuel_id,
                        end_fuel_id=point.fuel_id,
                        start_date=opening.reading_date,
                        end_date=point.reading_date,
                        start_odometer_km=opening.odometer_km,
                        end_odometer_km=point.odometer_km,
                        distance_km=distance,
                        volume_l=pending_volume,
                        cost=pending_cost,
                    )
                )
            # A zero-distance "segment" is ignored, and the closing full tank
            # becomes the new opening baseline.
            opening = point
            pending_volume = Decimal("0")
            pending_cost = Decimal("0")

    return segments


def filter_segments(
    segments: list[ConsumptionSegment],
    from_date: date | None,
    to_date: date | None,
) -> list[ConsumptionSegment]:
    """Period is assigned by the closing fill-up date (inclusive bounds)."""
    result = []
    for segment in segments:
        if from_date is not None and segment.end_date < from_date:
            continue
        if to_date is not None and segment.end_date > to_date:
            continue
        result.append(segment)
    return result


def summarize_segments(segments: list[ConsumptionSegment]) -> ConsumptionSummary:
    if not segments:
        return ConsumptionSummary(
            average_l_per_100km=None,
            latest_l_per_100km=None,
            average_cost_per_km=None,
            segments=[],
            reason=(
                "Недостаточно данных: нужны как минимум две заправки до полного бака "
                "с пробегом больше нуля между ними."
            ),
        )

    total_volume = sum((s.volume_l for s in segments), Decimal("0"))
    total_cost = sum((s.cost for s in segments), Decimal("0"))
    total_distance = sum(s.distance_km for s in segments)
    average = (total_volume / Decimal(total_distance) * Decimal(100)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    cost_per_km = (total_cost / Decimal(total_distance)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    return ConsumptionSummary(
        average_l_per_100km=average,
        latest_l_per_100km=segments[-1].l_per_100km,
        average_cost_per_km=cost_per_km,
        segments=segments,
        reason=None,
    )


def analyze_consumption(
    points: list[FuelPoint],
    from_date: date | None = None,
    to_date: date | None = None,
) -> ConsumptionSummary:
    """Calculate consumption over the whole history, then apply the period filter."""
    all_segments = calculate_segments(points)
    scoped = filter_segments(all_segments, from_date, to_date)
    return summarize_segments(scoped)
