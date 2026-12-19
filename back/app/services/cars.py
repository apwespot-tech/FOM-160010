from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request, not_found
from app.models import Car, OdometerReading, OdometerSource, User
from app.schemas.car import CarCreate, CarOut, CarUpdate


async def get_owned_car(session: AsyncSession, car_id: int, user_id: int) -> Car:
    car = (
        await session.execute(
            select(Car).where(Car.id == car_id, Car.user_id == user_id)
        )
    ).scalar_one_or_none()
    if car is None:
        raise not_found("Автомобиль")
    return car


def display_name(car: Car) -> str:
    return car.nickname or f"{car.make} {car.model}"


async def _serialize_cars(session: AsyncSession, cars: list[Car]) -> list[CarOut]:
    if not cars:
        return []
    ids = [c.id for c in cars]
    readings = (
        await session.execute(
            select(OdometerReading)
            .where(OdometerReading.car_id.in_(ids))
            .order_by(OdometerReading.car_id, OdometerReading.reading_date, OdometerReading.id)
        )
    ).scalars().all()
    by_car: dict[int, list[OdometerReading]] = {}
    for reading in readings:
        by_car.setdefault(reading.car_id, []).append(reading)

    result: list[CarOut] = []
    for car in cars:
        history = by_car.get(car.id, [])
        latest = history[-1] if history else None
        earliest = history[0] if history else None
        result.append(
            CarOut(
                id=car.id,
                make=car.make,
                model=car.model,
                year=car.year,
                vin=car.vin,
                plate_number=car.plate_number,
                nickname=car.nickname,
                body_type=car.body_type,
                fuel_type=car.fuel_type,
                transmission=car.transmission,
                engine_volume_l=float(car.engine_volume_l)
                if car.engine_volume_l is not None
                else None,
                power_hp=car.power_hp,
                tank_capacity_l=float(car.tank_capacity_l)
                if car.tank_capacity_l is not None
                else None,
                color=car.color,
                current_odometer_km=latest.value_km if latest else None,
                current_odometer_date=latest.reading_date if latest else None,
                history_started_at=earliest.reading_date if earliest else None,
                created_at=car.created_at,
            )
        )
    return result


async def list_cars(session: AsyncSession, user: User) -> list[CarOut]:
    cars = (
        await session.execute(
            select(Car)
            .where(Car.user_id == user.id)
            .order_by(Car.created_at.desc(), Car.id.desc())
        )
    ).scalars().all()
    return await _serialize_cars(session, list(cars))


async def get_car_out(session: AsyncSession, car: Car) -> CarOut:
    items = await _serialize_cars(session, [car])
    return items[0]


async def create_car(session: AsyncSession, user: User, payload: CarCreate) -> CarOut:
    if payload.initial_odometer_date > date.today():
        raise bad_request(
            "car_future_date", "Дата начального показания не может быть в будущем"
        )
    data = payload.model_dump()
    initial_km = data.pop("initial_odometer_km")
    initial_date = data.pop("initial_odometer_date")
    car = Car(user_id=user.id, **data)
    session.add(car)
    await session.flush()
    session.add(
        OdometerReading(
            car_id=car.id,
            reading_date=initial_date,
            value_km=initial_km,
            source=OdometerSource.INITIAL,
            note="Начало учёта",
        )
    )
    await session.commit()
    await session.refresh(car)
    return await get_car_out(session, car)


async def update_car(
    session: AsyncSession, car: Car, payload: CarUpdate
) -> CarOut:
    data = payload.model_dump(exclude_unset=True)
    for field in ("make", "model", "year", "fuel_type"):
        if field in data and data[field] is None:
            raise bad_request("car_required_field", "Обязательное поле не может быть пустым")
    for field, value in data.items():
        setattr(car, field, value)
    await session.commit()
    await session.refresh(car)
    return await get_car_out(session, car)


async def delete_car(session: AsyncSession, car: Car) -> None:
    await session.delete(car)
    await session.commit()
