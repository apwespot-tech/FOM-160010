from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request, not_found
from app.domain.fuel import (
    ASSUMPTIONS,
    ConsumptionSummary,
    FuelPoint,
    analyze_consumption,
)
from app.models import Car, Expense, ExpenseCategory, FuelEntry, OdometerReading, OdometerSource, User
from app.schemas.fuel import (
    ConsumptionOut,
    ConsumptionSegmentOut,
    FuelCreate,
    FuelEntryOut,
    FuelUpdate,
)
from app.services.cars import get_owned_car
from app.services.odometer import create_reading, update_reading


def _validate_range(from_date: date | None, to_date: date | None) -> None:
    if from_date is not None and to_date is not None and from_date > to_date:
        raise bad_request(
            "invalid_date_range", "Начало периода не может быть позже окончания"
        )


def _to_fuel_out(entry: FuelEntry, reading: OdometerReading) -> FuelEntryOut:
    price = (
        (entry.total_cost / entry.volume_l).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if entry.volume_l > 0
        else None
    )
    return FuelEntryOut(
        id=entry.id,
        car_id=entry.car_id,
        odometer_reading_id=entry.odometer_reading_id,
        reading_date=reading.reading_date,
        odometer_km=reading.value_km,
        volume_l=float(entry.volume_l),
        total_cost=float(entry.total_cost),
        price_per_l=float(price) if price is not None else None,
        is_full_tank=entry.is_full_tank,
        fuel_type=entry.fuel_type,
        station=entry.station,
        note=entry.note,
        created_at=entry.created_at,
    )


async def get_owned_fuel(
    session: AsyncSession, fuel_id: int, user_id: int
) -> tuple[FuelEntry, OdometerReading, Car]:
    row = (
        await session.execute(
            select(FuelEntry, OdometerReading, Car)
            .join(OdometerReading, FuelEntry.odometer_reading_id == OdometerReading.id)
            .join(Car, FuelEntry.car_id == Car.id)
            .where(FuelEntry.id == fuel_id, Car.user_id == user_id)
        )
    ).first()
    if row is None:
        raise not_found("Заправка")
    return row[0], row[1], row[2]


async def list_fuel_entries(
    session: AsyncSession,
    car_id: int,
    user_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[FuelEntryOut]:
    car = await get_owned_car(session, car_id, user_id)
    _validate_range(from_date, to_date)
    query = (
        select(FuelEntry, OdometerReading)
        .join(OdometerReading, FuelEntry.odometer_reading_id == OdometerReading.id)
        .where(FuelEntry.car_id == car.id)
    )
    if from_date is not None:
        query = query.where(OdometerReading.reading_date >= from_date)
    if to_date is not None:
        query = query.where(OdometerReading.reading_date <= to_date)
    query = query.order_by(
        OdometerReading.reading_date.desc(), OdometerReading.id.desc()
    )
    rows = (await session.execute(query)).all()
    return [_to_fuel_out(entry, reading) for entry, reading in rows]


async def create_fuel_entry(
    session: AsyncSession, car_id: int, user_id: int, payload: FuelCreate
) -> FuelEntryOut:
    car = await get_owned_car(session, car_id, user_id)
    reading = await create_reading(
        session,
        car,
        reading_date=payload.reading_date,
        value_km=payload.odometer_km,
        source=OdometerSource.FUEL,
        note=payload.note,
        acknowledge_warnings=payload.acknowledge_warnings,
    )
    entry = FuelEntry(
        car_id=car.id,
        odometer_reading_id=reading.id,
        volume_l=payload.volume_l,
        total_cost=payload.total_cost,
        is_full_tank=payload.is_full_tank,
        fuel_type=payload.fuel_type,
        station=payload.station,
        note=payload.note,
    )
    session.add(entry)
    await session.flush()
    session.add(
        Expense(
            car_id=car.id,
            expense_date=reading.reading_date,
            category=ExpenseCategory.FUEL,
            amount=payload.total_cost,
            note=payload.station or "Заправка",
            fuel_entry_id=entry.id,
        )
    )
    await session.commit()
    await session.refresh(entry)
    return _to_fuel_out(entry, reading)


async def update_fuel_entry(
    session: AsyncSession,
    fuel_id: int,
    user_id: int,
    payload: FuelUpdate,
) -> FuelEntryOut:
    entry, reading, car = await get_owned_fuel(session, fuel_id, user_id)
    data = payload.model_dump(exclude_unset=True)
    acknowledge = bool(data.pop("acknowledge_warnings", False))

    for field in ("reading_date", "odometer_km", "volume_l", "total_cost", "is_full_tank"):
        if field in data and data[field] is None:
            raise bad_request("fuel_required_field", "Обязательное поле не может быть пустым")

    new_date = data.pop("reading_date", None)
    new_value = data.pop("odometer_km", None)
    try:
        await update_reading(
            session,
            car,
            reading,
            new_date=new_date,
            new_value=new_value,
            reason="Корректировка при редактировании заправки",
            acknowledge_warnings=acknowledge,
        )
    except Exception:
        await session.rollback()
        raise

    for field, value in data.items():
        setattr(entry, field, value)

    expense = (
        await session.execute(
            select(Expense).where(Expense.fuel_entry_id == entry.id)
        )
    ).scalar_one_or_none()
    if expense is None:
        expense = Expense(
            car_id=entry.car_id,
            category=ExpenseCategory.FUEL,
            fuel_entry_id=entry.id,
        )
        session.add(expense)
    expense.expense_date = reading.reading_date
    expense.amount = entry.total_cost
    expense.note = entry.station or "Заправка"

    await session.commit()
    await session.refresh(entry)
    await session.refresh(reading)
    return _to_fuel_out(entry, reading)


async def delete_fuel_entry(session: AsyncSession, fuel_id: int, user_id: int) -> None:
    entry, reading, _ = await get_owned_fuel(session, fuel_id, user_id)
    await session.delete(entry)
    await session.flush()
    # The reading exists only for this fill-up; remove it so it does not stay
    # in the odometer history as a phantom measurement.
    await session.delete(reading)
    await session.commit()


async def load_fuel_points(
    session: AsyncSession, car_ids: list[int]
) -> dict[int, list[FuelPoint]]:
    if not car_ids:
        return {}
    rows = (
        await session.execute(
            select(FuelEntry, OdometerReading)
            .join(OdometerReading, FuelEntry.odometer_reading_id == OdometerReading.id)
            .where(FuelEntry.car_id.in_(car_ids))
            .order_by(
                FuelEntry.car_id,
                OdometerReading.reading_date,
                OdometerReading.id,
            )
        )
    ).all()
    points: dict[int, list[FuelPoint]] = {car_id: [] for car_id in car_ids}
    for entry, reading in rows:
        points[entry.car_id].append(
            FuelPoint(
                fuel_id=entry.id,
                reading_id=reading.id,
                reading_date=reading.reading_date,
                odometer_km=reading.value_km,
                volume_l=entry.volume_l,
                total_cost=entry.total_cost,
                is_full_tank=entry.is_full_tank,
            )
        )
    return points


def _to_consumption_out(summary: ConsumptionSummary) -> ConsumptionOut:
    return ConsumptionOut(
        average_l_per_100km=float(summary.average_l_per_100km)
        if summary.average_l_per_100km is not None
        else None,
        latest_l_per_100km=float(summary.latest_l_per_100km)
        if summary.latest_l_per_100km is not None
        else None,
        average_cost_per_km=float(summary.average_cost_per_km)
        if summary.average_cost_per_km is not None
        else None,
        segment_count=summary.segment_count,
        segments=[
            ConsumptionSegmentOut(
                start_fuel_id=s.start_fuel_id,
                end_fuel_id=s.end_fuel_id,
                start_date=s.start_date,
                end_date=s.end_date,
                start_odometer_km=s.start_odometer_km,
                end_odometer_km=s.end_odometer_km,
                distance_km=s.distance_km,
                volume_l=float(s.volume_l),
                cost=float(s.cost),
                l_per_100km=float(s.l_per_100km),
                cost_per_km=float(s.cost_per_km),
            )
            for s in summary.segments
        ],
        reason=summary.reason,
        assumptions=list(ASSUMPTIONS),
    )


async def get_consumption(
    session: AsyncSession,
    car_id: int,
    user_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ConsumptionOut:
    car = await get_owned_car(session, car_id, user_id)
    _validate_range(from_date, to_date)
    grouped = await load_fuel_points(session, [car.id])
    summary = analyze_consumption(grouped.get(car.id, []), from_date, to_date)
    return _to_consumption_out(summary)
