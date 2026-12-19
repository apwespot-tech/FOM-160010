from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.maintenance import (
    RecordCreate,
    RecordOut,
    RecordUpdate,
    RuleCreate,
    RuleOut,
    RuleUpdate,
    ScheduleItemOut,
)
from app.services import maintenance as maintenance_service

router = APIRouter(tags=["maintenance"])


# Rules ---------------------------------------------------------------------


@router.get("/cars/{car_id}/maintenance/rules", response_model=list[RuleOut])
async def list_rules(
    car_id: int, session: DbSession, user: CurrentUser
) -> list[RuleOut]:
    return await maintenance_service.list_rules(session, car_id, user.id)


@router.post(
    "/cars/{car_id}/maintenance/rules",
    response_model=RuleOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_rule(
    car_id: int, payload: RuleCreate, session: DbSession, user: CurrentUser
) -> RuleOut:
    return await maintenance_service.create_rule(session, car_id, user.id, payload)


@router.patch("/maintenance/rules/{rule_id}", response_model=RuleOut)
async def update_rule(
    rule_id: int, payload: RuleUpdate, session: DbSession, user: CurrentUser
) -> RuleOut:
    return await maintenance_service.update_rule(session, rule_id, user.id, payload)


@router.delete(
    "/maintenance/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_rule(
    rule_id: int, session: DbSession, user: CurrentUser
) -> Response:
    await maintenance_service.delete_rule(session, rule_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/cars/{car_id}/maintenance/schedule", response_model=list[ScheduleItemOut]
)
async def get_schedule(
    car_id: int, session: DbSession, user: CurrentUser
) -> list[ScheduleItemOut]:
    return await maintenance_service.get_schedule_for_car(session, car_id, user.id)


# Records -------------------------------------------------------------------


@router.get("/cars/{car_id}/maintenance/records", response_model=list[RecordOut])
async def list_records(
    car_id: int, session: DbSession, user: CurrentUser
) -> list[RecordOut]:
    return await maintenance_service.list_records(session, car_id, user.id)


@router.post(
    "/cars/{car_id}/maintenance/records",
    response_model=RecordOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_record(
    car_id: int, payload: RecordCreate, session: DbSession, user: CurrentUser
) -> RecordOut:
    return await maintenance_service.create_record(session, car_id, user.id, payload)


@router.patch("/maintenance/records/{record_id}", response_model=RecordOut)
async def update_record(
    record_id: int,
    payload: RecordUpdate,
    session: DbSession,
    user: CurrentUser,
) -> RecordOut:
    return await maintenance_service.update_record(
        session, record_id, user.id, payload
    )


@router.delete(
    "/maintenance/records/{record_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_record(
    record_id: int, session: DbSession, user: CurrentUser
) -> Response:
    await maintenance_service.delete_record(session, record_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
