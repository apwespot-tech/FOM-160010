from datetime import date

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.fuel import ConsumptionOut, FuelCreate, FuelEntryOut, FuelUpdate
from app.services import fuel as fuel_service

router = APIRouter(tags=["fuel"])


@router.get("/cars/{car_id}/fuel", response_model=list[FuelEntryOut])
async def list_fuel(
    car_id: int,
    session: DbSession,
    user: CurrentUser,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> list[FuelEntryOut]:
    return await fuel_service.list_fuel_entries(
        session, car_id, user.id, from_date=from_date, to_date=to_date
    )


@router.post(
    "/cars/{car_id}/fuel",
    response_model=FuelEntryOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_fuel(
    car_id: int,
    payload: FuelCreate,
    session: DbSession,
    user: CurrentUser,
) -> FuelEntryOut:
    return await fuel_service.create_fuel_entry(session, car_id, user.id, payload)


@router.get("/cars/{car_id}/fuel/consumption", response_model=ConsumptionOut)
async def get_consumption(
    car_id: int,
    session: DbSession,
    user: CurrentUser,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> ConsumptionOut:
    return await fuel_service.get_consumption(
        session, car_id, user.id, from_date=from_date, to_date=to_date
    )


@router.patch("/fuel/{fuel_id}", response_model=FuelEntryOut)
async def update_fuel(
    fuel_id: int,
    payload: FuelUpdate,
    session: DbSession,
    user: CurrentUser,
) -> FuelEntryOut:
    return await fuel_service.update_fuel_entry(session, fuel_id, user.id, payload)


@router.delete("/fuel/{fuel_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_fuel(fuel_id: int, session: DbSession, user: CurrentUser) -> Response:
    await fuel_service.delete_fuel_entry(session, fuel_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
