from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.models import OdometerSource
from app.schemas.odometer import (
    OdometerCorrectionCreate,
    OdometerReadingCreate,
    OdometerReadingOut,
)
from app.services import cars as car_service
from app.services import odometer as odometer_service

router = APIRouter(tags=["odometer"])


@router.get("/cars/{car_id}/odometer", response_model=list[OdometerReadingOut])
async def list_odometer(
    car_id: int, session: DbSession, user: CurrentUser
) -> list[OdometerReadingOut]:
    car = await car_service.get_owned_car(session, car_id, user.id)
    return await odometer_service.list_readings_out(session, car.id)


@router.post(
    "/cars/{car_id}/odometer",
    response_model=OdometerReadingOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_odometer_reading(
    car_id: int,
    payload: OdometerReadingCreate,
    session: DbSession,
    user: CurrentUser,
) -> OdometerReadingOut:
    car = await car_service.get_owned_car(session, car_id, user.id)
    reading = await odometer_service.create_reading(
        session,
        car,
        reading_date=payload.reading_date,
        value_km=payload.value_km,
        source=OdometerSource.MANUAL,
        note=payload.note,
        acknowledge_warnings=payload.acknowledge_warnings,
    )
    await session.commit()
    await session.refresh(reading)
    return await odometer_service.get_reading_out(session, [reading])


@router.post(
    "/odometer/{reading_id}/corrections", response_model=OdometerReadingOut
)
async def correct_odometer_reading(
    reading_id: int,
    payload: OdometerCorrectionCreate,
    session: DbSession,
    user: CurrentUser,
) -> OdometerReadingOut:
    reading, car = await odometer_service.get_owned_reading(
        session, reading_id, user.id
    )
    return await odometer_service.correct_reading(
        session,
        car,
        reading,
        value_km=payload.value_km,
        reason=payload.reason,
        acknowledge_warnings=payload.acknowledge_warnings,
    )


@router.delete("/odometer/{reading_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_odometer_reading(
    reading_id: int, session: DbSession, user: CurrentUser
) -> Response:
    reading, _ = await odometer_service.get_owned_reading(
        session, reading_id, user.id
    )
    await odometer_service.delete_reading(session, reading)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
