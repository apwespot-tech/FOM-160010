from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.api.v1 import auth, cars, dashboard, expenses, fuel, maintenance, odometer

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(cars.router)
api_router.include_router(odometer.router)
api_router.include_router(fuel.router)
api_router.include_router(expenses.router)
api_router.include_router(maintenance.router)
api_router.include_router(dashboard.router)


@api_router.get("/health", tags=["health"])
async def health(session: DbSession) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}
