from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.car import CarCreate, CarOut, CarUpdate
from app.services import cars as car_service

router = APIRouter(prefix="/cars", tags=["cars"])


@router.get("", response_model=list[CarOut])
async def list_cars(session: DbSession, user: CurrentUser) -> list[CarOut]:
    return await car_service.list_cars(session, user)


@router.post("", response_model=CarOut, status_code=status.HTTP_201_CREATED)
async def create_car(
    payload: CarCreate, session: DbSession, user: CurrentUser
) -> CarOut:
    return await car_service.create_car(session, user, payload)


@router.get("/{car_id}", response_model=CarOut)
async def get_car(car_id: int, session: DbSession, user: CurrentUser) -> CarOut:
    car = await car_service.get_owned_car(session, car_id, user.id)
    return await car_service.get_car_out(session, car)


@router.patch("/{car_id}", response_model=CarOut)
async def update_car(
    car_id: int, payload: CarUpdate, session: DbSession, user: CurrentUser
) -> CarOut:
    car = await car_service.get_owned_car(session, car_id, user.id)
    return await car_service.update_car(session, car, payload)


@router.delete("/{car_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_car(car_id: int, session: DbSession, user: CurrentUser) -> Response:
    car = await car_service.get_owned_car(session, car_id, user.id)
    await car_service.delete_car(session, car)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
