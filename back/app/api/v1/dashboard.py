from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.dashboard import DashboardOut
from app.services import dashboard as dashboard_service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
async def get_dashboard(
    session: DbSession,
    user: CurrentUser,
    car_id: int | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> DashboardOut:
    return await dashboard_service.get_dashboard(
        session,
        user.id,
        car_id=car_id,
        from_date=from_date,
        to_date=to_date,
    )
