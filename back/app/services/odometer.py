from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, bad_request, conflict
from app.domain.odometer import (
    MAX_ODOMETER_KM,
    OdometerRuleError,
    OdometerWarning,
    ReadingPoint,
    find_neighbors,
    validate_odometer_value,
)
from app.models import (
    Car,
    FuelEntry,
    MaintenanceRecord,
    OdometerCorrection,
    OdometerReading,
    OdometerSource,
)
from app.schemas.odometer import (
    CorrectionOut,
    LinkedEntryOut,
    OdometerReadingOut,
)


async def _load_points(session: AsyncSession, car_id: int) -> list[ReadingPoint]:
    rows = (
        await session.execute(
            select(
                OdometerReading.id,
                OdometerReading.reading_date,
                OdometerReading.value_km,
            )
            .where(OdometerReading.car_id == car_id)
            .order_by(OdometerReading.reading_date, OdometerReading.id)
        )
    ).all()
    return [
        ReadingPoint(id=row.id, reading_date=row.reading_date, value_km=row.value_km)
        for row in rows
    ]


def _raise_rule_error(exc: OdometerRuleError) -> None:
    raise AppError(422, exc.code, exc.message, exc.details or None) from exc


def _check_warnings(
    warnings: list[OdometerWarning], acknowledge_warnings: bool
) -> list[OdometerWarning]:
    if warnings and not acknowledge_warnings:
        raise conflict(
            "odometer_confirmation_required",
            "Значение пробега выглядит подозрительно. Подтвердите, что оно верное.",
            {"warnings": [w.as_dict() for w in warnings]},
        )
    return warnings


async def create_reading(
    session: AsyncSession,
    car: Car,
    *,
    reading_date: date,
    value_km: int,
    source: OdometerSource,
    note: str | None = None,
    acknowledge_warnings: bool = False,
    today: date | None = None,
) -> OdometerReading:
    today = today or date.today()
    points = await _load_points(session, car.id)
    history_start = min((p.reading_date for p in points), default=None)
    previous, following = find_neighbors(points, reading_date, reading_id=None)
    try:
        warnings = validate_odometer_value(
            value_km=value_km,
            reading_date=reading_date,
            today=today,
            history_start=history_start,
            previous=previous,
            following=following,
        )
    except OdometerRuleError as exc:
        _raise_rule_error(exc)
    _check_warnings(warnings, acknowledge_warnings)

    reading = OdometerReading(
        car_id=car.id,
        reading_date=reading_date,
        value_km=value_km,
        source=source,
        note=note,
    )
    session.add(reading)
    await session.flush()
    return reading


async def update_reading(
    session: AsyncSession,
    car: Car,
    reading: OdometerReading,
    *,
    new_date: date | None = None,
    new_value: int | None = None,
    reason: str,
    acknowledge_warnings: bool = False,
    today: date | None = None,
) -> list[OdometerWarning]:
    """Edit a reading, revalidating its position in the odometer timeline."""
    today = today or date.today()
    target_date = new_date if new_date is not None else reading.reading_date
    target_value = new_value if new_value is not None else reading.value_km
    if target_date == reading.reading_date and target_value == reading.value_km:
        return []

    points = await _load_points(session, car.id)
    other_dates = [p.reading_date for p in points if p.id != reading.id]
    if target_date == reading.reading_date:
        history_start = min(other_dates + [target_date]) if other_dates else target_date
    else:
        history_start = min(other_dates) if other_dates else None

    previous, following = find_neighbors(
        points, target_date, reading_id=reading.id, exclude_id=reading.id
    )
    try:
        warnings = validate_odometer_value(
            value_km=target_value,
            reading_date=target_date,
            today=today,
            history_start=history_start,
            previous=previous,
            following=following,
        )
    except OdometerRuleError as exc:
        _raise_rule_error(exc)
    _check_warnings(warnings, acknowledge_warnings)

    if target_value != reading.value_km:
        session.add(
            OdometerCorrection(
                reading_id=reading.id,
                old_value_km=reading.value_km,
                new_value_km=target_value,
                reason=reason,
            )
        )
        reading.value_km = target_value
    reading.reading_date = target_date
    await session.flush()
    return warnings


async def correct_reading(
    session: AsyncSession,
    car: Car,
    reading: OdometerReading,
    *,
    value_km: int,
    reason: str,
    acknowledge_warnings: bool = False,
) -> OdometerReadingOut:
    if value_km == reading.value_km:
        raise bad_request("correction_no_change", "Новое значение совпадает с текущим")
    await update_reading(
        session,
        car,
        reading,
        new_value=value_km,
        reason=reason,
        acknowledge_warnings=acknowledge_warnings,
    )
    await session.commit()
    await session.refresh(reading)
    return await get_reading_out(session, [reading])


async def delete_reading(session: AsyncSession, reading: OdometerReading) -> None:
    if reading.source != OdometerSource.MANUAL:
        reason = (
            "Начальное показание нельзя удалить — его можно только скорректировать"
            if reading.source == OdometerSource.INITIAL
            else "Показание создано заправкой или записью ТО. Удалите или измените эту запись"
        )
        raise conflict("reading_not_removable", reason)

    fuel_id = (
        await session.execute(
            select(FuelEntry.id).where(FuelEntry.odometer_reading_id == reading.id)
        )
    ).scalar_one_or_none()
    maintenance_id = (
        await session.execute(
            select(MaintenanceRecord.id).where(
                MaintenanceRecord.odometer_reading_id == reading.id
            )
        )
    ).scalar_one_or_none()
    if fuel_id is not None or maintenance_id is not None:
        raise conflict(
            "reading_in_use",
            "Показание используется в другой записи и не может быть удалено",
        )
    await session.delete(reading)
    await session.commit()


async def _serialize_readings(
    session: AsyncSession, readings: list[OdometerReading]
) -> list[OdometerReadingOut]:
    if not readings:
        return []
    ids = [r.id for r in readings]
    corrections = (
        await session.execute(
            select(OdometerCorrection)
            .where(OdometerCorrection.reading_id.in_(ids))
            .order_by(OdometerCorrection.corrected_at.desc(), OdometerCorrection.id.desc())
        )
    ).scalars().all()
    corrections_by_reading: dict[int, list[CorrectionOut]] = {}
    for item in corrections:
        corrections_by_reading.setdefault(item.reading_id, []).append(
            CorrectionOut(
                id=item.id,
                old_value_km=item.old_value_km,
                new_value_km=item.new_value_km,
                reason=item.reason,
                corrected_at=item.corrected_at,
            )
        )

    linked: dict[int, LinkedEntryOut] = {}
    fuel_rows = (
        await session.execute(
            select(
                FuelEntry.id,
                FuelEntry.odometer_reading_id,
                FuelEntry.station,
            ).where(FuelEntry.odometer_reading_id.in_(ids))
        )
    ).all()
    for row in fuel_rows:
        linked[row.odometer_reading_id] = LinkedEntryOut(
            kind="fuel", id=row.id, title=row.station or "Заправка"
        )
    maintenance_rows = (
        await session.execute(
            select(
                MaintenanceRecord.id,
                MaintenanceRecord.odometer_reading_id,
                MaintenanceRecord.title,
            ).where(MaintenanceRecord.odometer_reading_id.in_(ids))
        )
    ).all()
    for row in maintenance_rows:
        linked[row.odometer_reading_id] = LinkedEntryOut(
            kind="maintenance", id=row.id, title=row.title
        )

    return [
        OdometerReadingOut(
            id=r.id,
            car_id=r.car_id,
            reading_date=r.reading_date,
            value_km=r.value_km,
            source=r.source,
            note=r.note,
            created_at=r.created_at,
            updated_at=r.updated_at,
            linked_entry=linked.get(r.id),
            corrections=corrections_by_reading.get(r.id, []),
        )
        for r in readings
    ]


async def get_reading_out(
    session: AsyncSession, readings: list[OdometerReading]
) -> OdometerReadingOut:
    items = await _serialize_readings(session, readings[:1])
    return items[0]


async def list_readings_out(
    session: AsyncSession, car_id: int
) -> list[OdometerReadingOut]:
    readings = (
        await session.execute(
            select(OdometerReading)
            .where(OdometerReading.car_id == car_id)
            .order_by(OdometerReading.reading_date.desc(), OdometerReading.id.desc())
        )
    ).scalars().all()
    return await _serialize_readings(session, list(readings))


async def get_owned_reading(
    session: AsyncSession, reading_id: int, user_id: int
) -> tuple[OdometerReading, Car]:
    row = (
        await session.execute(
            select(OdometerReading, Car)
            .join(Car, OdometerReading.car_id == Car.id)
            .where(OdometerReading.id == reading_id, Car.user_id == user_id)
        )
    ).first()
    if row is None:
        from app.core.exceptions import not_found

        raise not_found("Показание одометра")
    return row[0], row[1]


async def get_latest_reading(
    session: AsyncSession, car_id: int
) -> OdometerReading | None:
    return (
        await session.execute(
            select(OdometerReading)
            .where(OdometerReading.car_id == car_id)
            .order_by(OdometerReading.reading_date.desc(), OdometerReading.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


__all__ = [
    "MAX_ODOMETER_KM",
    "correct_reading",
    "create_reading",
    "delete_reading",
    "get_latest_reading",
    "get_owned_reading",
    "get_reading_out",
    "list_readings_out",
    "update_reading",
]
