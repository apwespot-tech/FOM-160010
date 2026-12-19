from datetime import date
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request, not_found
from app.domain.maintenance import (
    CompletionPoint,
    OdometerPoint,
    RuleSpec,
    ScheduleEvaluation,
    evaluate_schedule,
)
from app.models import (
    STATUS_SEVERITY,
    Car,
    Expense,
    ExpenseCategory,
    MaintenanceRecord,
    MaintenanceRule,
    OdometerReading,
    OdometerSource,
    User,
)
from app.schemas.maintenance import (
    MileageTriggerOut,
    RecordCreate,
    RecordOut,
    RecordUpdate,
    RuleCreate,
    RuleOut,
    RuleUpdate,
    ScheduleItemOut,
    TimeTriggerOut,
)
from app.services.cars import display_name, get_owned_car
from app.services.odometer import create_reading, get_latest_reading, update_reading

_UNSET = object()
NO_RULES_MESSAGE = "Регламенты не настроены"


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------


async def get_owned_rule(
    session: AsyncSession, rule_id: int, user_id: int
) -> tuple[MaintenanceRule, Car]:
    row = (
        await session.execute(
            select(MaintenanceRule, Car)
            .join(Car, MaintenanceRule.car_id == Car.id)
            .where(MaintenanceRule.id == rule_id, Car.user_id == user_id)
        )
    ).first()
    if row is None:
        raise not_found("Регламент")
    return row[0], row[1]


async def _get_rule_for_car(
    session: AsyncSession, rule_id: int, car_id: int
) -> MaintenanceRule:
    rule = (
        await session.execute(
            select(MaintenanceRule).where(
                MaintenanceRule.id == rule_id, MaintenanceRule.car_id == car_id
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise not_found("Регламент")
    return rule


async def _validate_baseline(
    session: AsyncSession, car: Car, baseline_date: date, baseline_odometer_km: int
) -> None:
    if baseline_date > date.today():
        raise bad_request(
            "rule_future_baseline", "Базовая дата регламента не может быть в будущем"
        )
    current = await get_latest_reading(session, car.id)
    if current is not None and baseline_odometer_km > current.value_km:
        raise bad_request(
            "baseline_above_current",
            "Базовый пробег не может превышать текущий пробег автомобиля",
            {"current_odometer_km": current.value_km},
        )


async def list_rules(
    session: AsyncSession, car_id: int, user_id: int
) -> list[RuleOut]:
    car = await get_owned_car(session, car_id, user_id)
    rules = (
        await session.execute(
            select(MaintenanceRule)
            .where(MaintenanceRule.car_id == car.id)
            .order_by(MaintenanceRule.created_at, MaintenanceRule.id)
        )
    ).scalars().all()
    return [RuleOut.model_validate(rule) for rule in rules]


async def create_rule(
    session: AsyncSession, car_id: int, user_id: int, payload: RuleCreate
) -> RuleOut:
    car = await get_owned_car(session, car_id, user_id)
    await _validate_baseline(
        session, car, payload.baseline_date, payload.baseline_odometer_km
    )
    rule = MaintenanceRule(car_id=car.id, **payload.model_dump())
    session.add(rule)
    await session.commit()
    await session.refresh(rule)
    return RuleOut.model_validate(rule)


async def update_rule(
    session: AsyncSession, rule_id: int, user_id: int, payload: RuleUpdate
) -> RuleOut:
    rule, car = await get_owned_rule(session, rule_id, user_id)
    data = payload.model_dump(exclude_unset=True)
    for field in ("title", "baseline_date", "baseline_odometer_km", "is_active"):
        if field in data and data[field] is None:
            raise bad_request("rule_required_field", "Обязательное поле не может быть пустым")

    merged_km = data.get("interval_km", rule.interval_km)
    merged_months = data.get("interval_months", rule.interval_months)
    if merged_km is None and merged_months is None:
        raise bad_request(
            "rule_no_intervals", "Укажите хотя бы один интервал: по пробегу или по времени"
        )

    merged_date = data.get("baseline_date", rule.baseline_date)
    merged_odo = data.get("baseline_odometer_km", rule.baseline_odometer_km)
    if "baseline_date" in data or "baseline_odometer_km" in data:
        await _validate_baseline(session, car, merged_date, merged_odo)

    for field, value in data.items():
        setattr(rule, field, value)
    await session.commit()
    await session.refresh(rule)
    return RuleOut.model_validate(rule)


async def delete_rule(session: AsyncSession, rule_id: int, user_id: int) -> None:
    rule, _ = await get_owned_rule(session, rule_id, user_id)
    await session.execute(
        update(MaintenanceRecord)
        .where(MaintenanceRecord.maintenance_rule_id == rule.id)
        .values(maintenance_rule_id=None)
    )
    await session.delete(rule)
    await session.commit()


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


def _to_record_out(
    record: MaintenanceRecord,
    reading: OdometerReading,
    rule_title: str | None,
    expense_id: int | None,
    cost: Any | None,
) -> RecordOut:
    return RecordOut(
        id=record.id,
        car_id=record.car_id,
        maintenance_rule_id=record.maintenance_rule_id,
        rule_title=rule_title,
        reading_date=reading.reading_date,
        odometer_km=reading.value_km,
        title=record.title,
        works=record.works,
        note=record.note,
        cost=float(cost) if cost is not None else None,
        expense_id=expense_id,
        odometer_reading_id=reading.id,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


_RECORD_QUERY = (
    select(
        MaintenanceRecord,
        OdometerReading,
        MaintenanceRule.title,
        Expense.id,
        Expense.amount,
    )
    .join(OdometerReading, MaintenanceRecord.odometer_reading_id == OdometerReading.id)
    .outerjoin(MaintenanceRule, MaintenanceRecord.maintenance_rule_id == MaintenanceRule.id)
    .outerjoin(Expense, Expense.maintenance_record_id == MaintenanceRecord.id)
)


async def get_record_out_by_id(session: AsyncSession, record_id: int) -> RecordOut:
    row = (await session.execute(_RECORD_QUERY.where(MaintenanceRecord.id == record_id))).first()
    if row is None:
        raise not_found("Запись ТО")
    record, reading, rule_title, expense_id, cost = row
    return _to_record_out(record, reading, rule_title, expense_id, cost)


async def get_owned_record(
    session: AsyncSession, record_id: int, user_id: int
) -> tuple[MaintenanceRecord, OdometerReading, Car]:
    row = (
        await session.execute(
            select(MaintenanceRecord, OdometerReading, Car)
            .join(OdometerReading, MaintenanceRecord.odometer_reading_id == OdometerReading.id)
            .join(Car, MaintenanceRecord.car_id == Car.id)
            .where(MaintenanceRecord.id == record_id, Car.user_id == user_id)
        )
    ).first()
    if row is None:
        raise not_found("Запись ТО")
    return row[0], row[1], row[2]


async def list_records(
    session: AsyncSession, car_id: int, user_id: int
) -> list[RecordOut]:
    car = await get_owned_car(session, car_id, user_id)
    rows = (
        await session.execute(
            _RECORD_QUERY.where(MaintenanceRecord.car_id == car.id).order_by(
                OdometerReading.reading_date.desc(), OdometerReading.id.desc()
            )
        )
    ).all()
    return [
        _to_record_out(record, reading, rule_title, expense_id, cost)
        for record, reading, rule_title, expense_id, cost in rows
    ]


async def create_record(
    session: AsyncSession, car_id: int, user_id: int, payload: RecordCreate
) -> RecordOut:
    car = await get_owned_car(session, car_id, user_id)
    if payload.maintenance_rule_id is not None:
        await _get_rule_for_car(session, payload.maintenance_rule_id, car.id)

    reading = await create_reading(
        session,
        car,
        reading_date=payload.reading_date,
        value_km=payload.odometer_km,
        source=OdometerSource.MAINTENANCE,
        note=payload.note,
        acknowledge_warnings=payload.acknowledge_warnings,
    )
    record = MaintenanceRecord(
        car_id=car.id,
        maintenance_rule_id=payload.maintenance_rule_id,
        odometer_reading_id=reading.id,
        title=payload.title,
        works=payload.works,
        note=payload.note,
    )
    session.add(record)
    await session.flush()
    if payload.cost is not None:
        session.add(
            Expense(
                car_id=car.id,
                expense_date=reading.reading_date,
                category=ExpenseCategory.MAINTENANCE,
                amount=payload.cost,
                note=payload.title,
                maintenance_record_id=record.id,
            )
        )
    await session.commit()
    await session.refresh(record)
    return await get_record_out_by_id(session, record.id)


async def update_record(
    session: AsyncSession, record_id: int, user_id: int, payload: RecordUpdate
) -> RecordOut:
    record, reading, car = await get_owned_record(session, record_id, user_id)
    data = payload.model_dump(exclude_unset=True)
    acknowledge = bool(data.pop("acknowledge_warnings", False))

    for field in ("reading_date", "odometer_km", "title", "works"):
        if field in data and data[field] is None:
            raise bad_request("record_required_field", "Обязательное поле не может быть пустым")

    if "maintenance_rule_id" in data and data["maintenance_rule_id"] is not None:
        await _get_rule_for_car(session, data["maintenance_rule_id"], car.id)

    new_date = data.pop("reading_date", None)
    new_value = data.pop("odometer_km", None)
    await update_reading(
        session,
        car,
        reading,
        new_date=new_date,
        new_value=new_value,
        reason="Корректировка при редактировании записи ТО",
        acknowledge_warnings=acknowledge,
    )

    cost_in = "cost" in data
    new_cost = data.pop("cost", None) if cost_in else _UNSET
    new_rule_id = data.pop("maintenance_rule_id", _UNSET)

    for field, value in data.items():
        setattr(record, field, value)
    if new_rule_id is not _UNSET:
        record.maintenance_rule_id = new_rule_id

    expense = (
        await session.execute(
            select(Expense).where(Expense.maintenance_record_id == record.id)
        )
    ).scalar_one_or_none()

    if cost_in:
        if new_cost is None:
            if expense is not None:
                await session.delete(expense)
                expense = None
        elif expense is not None:
            expense.amount = new_cost
            expense.expense_date = reading.reading_date
            expense.note = record.title
        else:
            session.add(
                Expense(
                    car_id=car.id,
                    expense_date=reading.reading_date,
                    category=ExpenseCategory.MAINTENANCE,
                    amount=new_cost,
                    note=record.title,
                    maintenance_record_id=record.id,
                )
            )
    elif expense is not None:
        expense.expense_date = reading.reading_date
        expense.note = record.title

    await session.commit()
    await session.refresh(record)
    await session.refresh(reading)
    return await get_record_out_by_id(session, record.id)


async def delete_record(session: AsyncSession, record_id: int, user_id: int) -> None:
    record, reading, _ = await get_owned_record(session, record_id, user_id)
    await session.delete(record)
    await session.flush()
    # The reading exists only for this maintenance record; remove it together
    # with the record so odometer history stays clean.
    await session.delete(reading)
    await session.commit()


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------


async def _build_car_schedule(
    session: AsyncSession, car: Car, today: date
) -> list[ScheduleItemOut]:
    rules = (
        await session.execute(
            select(MaintenanceRule)
            .where(MaintenanceRule.car_id == car.id, MaintenanceRule.is_active.is_(True))
            .order_by(MaintenanceRule.created_at, MaintenanceRule.id)
        )
    ).scalars().all()
    if not rules:
        return []

    latest = await get_latest_reading(session, car.id)
    current_odometer = latest.value_km if latest is not None else 0

    reading_rows = (
        await session.execute(
            select(OdometerReading.reading_date, OdometerReading.value_km)
            .where(OdometerReading.car_id == car.id, OdometerReading.reading_date <= today)
            .order_by(OdometerReading.reading_date, OdometerReading.id)
        )
    ).all()
    readings = [
        OdometerPoint(date=row.reading_date, odometer_km=row.value_km)
        for row in reading_rows
    ]

    rule_ids = [rule.id for rule in rules]
    completion_rows = (
        await session.execute(
            select(
                MaintenanceRecord.maintenance_rule_id,
                OdometerReading.reading_date,
                OdometerReading.value_km,
            )
            .join(
                OdometerReading,
                MaintenanceRecord.odometer_reading_id == OdometerReading.id,
            )
            .where(MaintenanceRecord.maintenance_rule_id.in_(rule_ids))
        )
    ).all()
    completions: dict[int, list[CompletionPoint]] = {rule_id: [] for rule_id in rule_ids}
    for rule_id, reading_date, value_km in completion_rows:
        completions.setdefault(rule_id, []).append(
            CompletionPoint(date=reading_date, odometer_km=value_km)
        )

    name = display_name(car)
    items: list[ScheduleItemOut] = []
    for rule in rules:
        spec = RuleSpec(
            id=rule.id,
            title=rule.title,
            interval_km=rule.interval_km,
            interval_months=rule.interval_months,
            baseline_date=rule.baseline_date,
            baseline_odometer_km=rule.baseline_odometer_km,
        )
        evaluation: ScheduleEvaluation = evaluate_schedule(
            spec,
            completions.get(rule.id, []),
            current_odometer,
            today,
            readings,
        )
        items.append(
            ScheduleItemOut(
                rule_id=rule.id,
                car_id=car.id,
                car_name=name,
                title=rule.title,
                description=rule.description,
                is_active=rule.is_active,
                anchor_date=evaluation.anchor_date,
                anchor_odometer_km=evaluation.anchor_odometer_km,
                current_odometer_km=current_odometer,
                interval_km=rule.interval_km,
                interval_months=rule.interval_months,
                mileage=MileageTriggerOut(
                    due_km=evaluation.mileage.due_km,
                    remaining_km=evaluation.mileage.remaining_km,
                    progress_percent=evaluation.mileage.progress_percent,
                    status=evaluation.mileage.status,
                    forecast_due_date=evaluation.mileage.forecast_due_date,
                )
                if evaluation.mileage is not None
                else None,
                time=TimeTriggerOut(
                    due_date=evaluation.time.due_date,
                    remaining_days=evaluation.time.remaining_days,
                    progress_percent=evaluation.time.progress_percent,
                    status=evaluation.time.status,
                )
                if evaluation.time is not None
                else None,
                status=evaluation.status,
                primary_trigger=evaluation.primary_trigger,
                effective_due_date=evaluation.effective_due_date,
                progress_percent=evaluation.progress_percent,
                min_remaining_fraction=evaluation.min_remaining_fraction,
            )
        )
    return items


def _schedule_sort_key(item: ScheduleItemOut) -> tuple[Any, ...]:
    return (
        STATUS_SEVERITY[item.status],
        item.min_remaining_fraction,
        item.car_name.lower(),
        item.title.lower(),
        item.rule_id,
    )


async def build_schedule_for_cars(
    session: AsyncSession, cars: list[Car], today: date | None = None
) -> list[ScheduleItemOut]:
    today = today or date.today()
    items: list[ScheduleItemOut] = []
    for car in cars:
        items.extend(await _build_car_schedule(session, car, today))
    items.sort(key=_schedule_sort_key)
    return items


async def get_schedule_for_car(
    session: AsyncSession, car_id: int, user_id: int
) -> list[ScheduleItemOut]:
    car = await get_owned_car(session, car_id, user_id)
    return await build_schedule_for_cars(session, [car])
