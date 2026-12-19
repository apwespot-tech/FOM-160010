from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request
from app.domain.analytics import (
    OdometerSample,
    distance_in_period,
    month_starts,
    percent_change,
    previous_period,
)
from app.domain.fuel import calculate_segments, filter_segments, summarize_segments
from app.models import (
    Car,
    Expense,
    ExpenseCategory,
    FuelEntry,
    MaintenanceRecord,
    OdometerReading,
)
from app.schemas.dashboard import (
    CategoryTotalOut,
    DashboardMetricsOut,
    DashboardOut,
    DashboardPeriodOut,
    DashboardTotalsOut,
    MonthlyTotalOut,
)
from app.services.cars import get_owned_car
from app.services.fuel import load_fuel_points
from app.services.maintenance import build_schedule_for_cars

MONTH_LABELS = [
    "янв",
    "фев",
    "мар",
    "апр",
    "май",
    "июн",
    "июл",
    "авг",
    "сен",
    "окт",
    "ноя",
    "дек",
]
MONEY = Decimal("0.01")


def _money(value: Decimal) -> float:
    return float(value.quantize(MONEY, rounding=ROUND_HALF_UP))


def _round2(value: float) -> float:
    return float(Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP))


async def _load_expenses(
    session: AsyncSession,
    car_ids: list[int],
    start: date,
    end: date,
) -> list[Expense]:
    if not car_ids:
        return []
    return list(
        (
            await session.execute(
                select(Expense)
                .where(
                    Expense.car_id.in_(car_ids),
                    Expense.expense_date >= start,
                    Expense.expense_date <= end,
                )
                .order_by(Expense.expense_date, Expense.id)
            )
        )
        .scalars()
        .all()
    )


async def _earliest_history_date(
    session: AsyncSession, car_ids: list[int]
) -> date | None:
    if not car_ids:
        return None
    min_reading = (
        await session.execute(
            select(func.min(OdometerReading.reading_date)).where(
                OdometerReading.car_id.in_(car_ids)
            )
        )
    ).scalar_one_or_none()
    min_expense = (
        await session.execute(
            select(func.min(Expense.expense_date)).where(Expense.car_id.in_(car_ids))
        )
    ).scalar_one_or_none()
    candidates = [d for d in (min_reading, min_expense) if d is not None]
    return min(candidates) if candidates else None


async def _readings_by_car(
    session: AsyncSession, car_ids: list[int]
) -> dict[int, list[OdometerSample]]:
    result: dict[int, list[OdometerSample]] = {car_id: [] for car_id in car_ids}
    if not car_ids:
        return result
    rows = (
        await session.execute(
            select(
                OdometerReading.car_id,
                OdometerReading.reading_date,
                OdometerReading.value_km,
            )
            .where(OdometerReading.car_id.in_(car_ids))
            .order_by(OdometerReading.car_id, OdometerReading.reading_date, OdometerReading.id)
        )
    ).all()
    for car_id, reading_date, value_km in rows:
        result[car_id].append(OdometerSample(date=reading_date, odometer_km=value_km))
    return result


async def _fuel_stats(
    session: AsyncSession, car_ids: list[int], start: date, end: date
) -> tuple[Decimal, int]:
    if not car_ids:
        return Decimal("0"), 0
    row = (
        await session.execute(
            select(
                func.coalesce(func.sum(FuelEntry.volume_l), 0),
                func.count(FuelEntry.id),
            )
            .join(OdometerReading, FuelEntry.odometer_reading_id == OdometerReading.id)
            .where(
                FuelEntry.car_id.in_(car_ids),
                OdometerReading.reading_date >= start,
                OdometerReading.reading_date <= end,
            )
        )
    ).one()
    return Decimal(row[0]), int(row[1])


async def _maintenance_count(
    session: AsyncSession, car_ids: list[int], start: date, end: date
) -> int:
    if not car_ids:
        return 0
    count = (
        await session.execute(
            select(func.count(MaintenanceRecord.id))
            .join(
                OdometerReading,
                MaintenanceRecord.odometer_reading_id == OdometerReading.id,
            )
            .where(
                MaintenanceRecord.car_id.in_(car_ids),
                OdometerReading.reading_date >= start,
                OdometerReading.reading_date <= end,
            )
        )
    ).scalar_one()
    return int(count)


def _empty_dashboard(start: date, end: date) -> DashboardOut:
    return DashboardOut(
        period=DashboardPeriodOut(
            from_date=start, to_date=end, days=(end - start).days + 1
        ),
        totals=DashboardTotalsOut(total=0.0, previous_total=None, delta_percent=None),
        by_category=[],
        monthly=[],
        metrics=DashboardMetricsOut(
            distance_km=0,
            cost_per_km=None,
            cost_per_day=0.0,
            fuel_liters=0.0,
            fillup_count=0,
            maintenance_count=0,
            average_consumption_l_per_100km=None,
            latest_consumption_l_per_100km=None,
            previous_distance_km=None,
        ),
        upcoming=[],
    )


async def get_dashboard(
    session: AsyncSession,
    user_id: int,
    *,
    car_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    today: date | None = None,
) -> DashboardOut:
    today = today or date.today()

    if car_id is not None:
        cars = [await get_owned_car(session, car_id, user_id)]
    else:
        cars = list(
            (
                await session.execute(
                    select(Car)
                    .where(Car.user_id == user_id)
                    .order_by(Car.created_at, Car.id)
                )
            )
            .scalars()
            .all()
        )
    car_ids = [car.id for car in cars]

    all_time = from_date is None and to_date is None
    if all_time:
        start = (await _earliest_history_date(session, car_ids)) or today
        end = today
    else:
        start = from_date if from_date is not None else today.replace(day=1)
        end = to_date if to_date is not None else today
        if start > end:
            raise bad_request(
                "invalid_date_range", "Начало периода не может быть позже окончания"
            )
    days = (end - start).days + 1

    # Expenses -------------------------------------------------------------
    expenses = await _load_expenses(session, car_ids, start, end)
    total = sum((e.amount for e in expenses), Decimal("0"))

    previous_total: Decimal | None = None
    previous_from: date | None = None
    previous_to: date | None = None
    if not all_time:
        previous_from, previous_to = previous_period(start, end)
        previous_expenses = await _load_expenses(
            session, car_ids, previous_from, previous_to
        )
        previous_total = sum((e.amount for e in previous_expenses), Decimal("0"))

    category_totals: dict[ExpenseCategory, Decimal] = {
        category: Decimal("0") for category in ExpenseCategory
    }
    for expense in expenses:
        category_totals[expense.category] += expense.amount

    by_category: list[CategoryTotalOut] = []
    if total > 0:
        for category, amount in sorted(
            category_totals.items(), key=lambda item: (-item[1], item[0].value)
        ):
            if amount > 0:
                by_category.append(
                    CategoryTotalOut(
                        category=category,
                        amount=_money(amount),
                        share_percent=float(
                            (amount / total * Decimal("100")).quantize(
                                Decimal("0.1"), rounding=ROUND_HALF_UP
                            )
                        ),
                    )
                )

    # Monthly series -------------------------------------------------------
    months = month_starts(start, end)
    month_buckets: dict[date, dict[str, Decimal]] = {
        month: {
            "fuel": Decimal("0"),
            "maintenance": Decimal("0"),
            "repair": Decimal("0"),
            "other": Decimal("0"),
        }
        for month in months
    }
    for expense in expenses:
        key = date(expense.expense_date.year, expense.expense_date.month, 1)
        bucket = month_buckets.get(key)
        if bucket is None:
            continue
        if expense.category == ExpenseCategory.FUEL:
            bucket["fuel"] += expense.amount
        elif expense.category == ExpenseCategory.MAINTENANCE:
            bucket["maintenance"] += expense.amount
        elif expense.category == ExpenseCategory.REPAIR:
            bucket["repair"] += expense.amount
        else:
            bucket["other"] += expense.amount

    monthly: list[MonthlyTotalOut] = []
    for month in months:
        bucket = month_buckets[month]
        bucket_total = sum(bucket.values(), Decimal("0"))
        monthly.append(
            MonthlyTotalOut(
                month=f"{month.year:04d}-{month.month:02d}",
                label=f"{MONTH_LABELS[month.month - 1]} {month.year}",
                total=_money(bucket_total),
                fuel=_money(bucket["fuel"]),
                maintenance=_money(bucket["maintenance"]),
                repair=_money(bucket["repair"]),
                other=_money(bucket["other"]),
            )
        )

    # Mileage & consumption metrics ---------------------------------------
    readings_by_car = await _readings_by_car(session, car_ids)
    distance_km = sum(
        distance_in_period(samples, None if all_time else start, end)
        for samples in readings_by_car.values()
    )
    previous_distance_km: int | None = None
    if not all_time and previous_from is not None and previous_to is not None:
        previous_distance_km = sum(
            distance_in_period(samples, previous_from, previous_to)
            for samples in readings_by_car.values()
        )

    fuel_liters, fillup_count = await _fuel_stats(session, car_ids, start, end)
    maintenance_count = await _maintenance_count(session, car_ids, start, end)

    points_by_car = await load_fuel_points(session, car_ids)
    all_segments = []
    for points in points_by_car.values():
        all_segments.extend(calculate_segments(points))
    scoped_segments = (
        all_segments if all_time else filter_segments(all_segments, start, end)
    )
    consumption = summarize_segments(scoped_segments)

    cost_per_km = (
        _round2(float(total / Decimal(distance_km))) if distance_km > 0 else None
    )
    cost_per_day = (
        _round2(float(total / Decimal(days))) if days > 0 else None
    )

    # Upcoming maintenance -------------------------------------------------
    schedule = await build_schedule_for_cars(session, cars, today=today)

    previous_total_value = (
        _money(previous_total) if previous_total is not None else None
    )
    delta = (
        percent_change(_money(total), previous_total_value)
        if previous_total_value is not None
        else None
    )

    return DashboardOut(
        period=DashboardPeriodOut(from_date=start, to_date=end, days=days),
        totals=DashboardTotalsOut(
            total=_money(total),
            previous_total=previous_total_value,
            delta_percent=delta,
        ),
        by_category=by_category,
        monthly=monthly,
        metrics=DashboardMetricsOut(
            distance_km=distance_km,
            cost_per_km=cost_per_km,
            cost_per_day=cost_per_day,
            fuel_liters=_money(fuel_liters),
            fillup_count=fillup_count,
            maintenance_count=maintenance_count,
            average_consumption_l_per_100km=float(consumption.average_l_per_100km)
            if consumption.average_l_per_100km is not None
            else None,
            latest_consumption_l_per_100km=float(consumption.latest_l_per_100km)
            if consumption.latest_l_per_100km is not None
            else None,
            previous_distance_km=previous_distance_km,
        ),
        upcoming=schedule[:6],
    )
