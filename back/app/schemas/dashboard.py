from datetime import date

from pydantic import BaseModel

from app.models.enums import ExpenseCategory
from app.schemas.maintenance import ScheduleItemOut


class DashboardPeriodOut(BaseModel):
    from_date: date
    to_date: date
    days: int


class DashboardTotalsOut(BaseModel):
    total: float
    previous_total: float | None
    delta_percent: float | None


class CategoryTotalOut(BaseModel):
    category: ExpenseCategory
    amount: float
    share_percent: float


class MonthlyTotalOut(BaseModel):
    month: str
    label: str
    total: float
    fuel: float
    maintenance: float
    repair: float
    other: float


class DashboardMetricsOut(BaseModel):
    distance_km: int
    cost_per_km: float | None
    cost_per_day: float | None
    fuel_liters: float
    fillup_count: int
    maintenance_count: int
    average_consumption_l_per_100km: float | None
    latest_consumption_l_per_100km: float | None
    previous_distance_km: int | None


class DashboardOut(BaseModel):
    period: DashboardPeriodOut
    totals: DashboardTotalsOut
    by_category: list[CategoryTotalOut]
    monthly: list[MonthlyTotalOut]
    metrics: DashboardMetricsOut
    upcoming: list[ScheduleItemOut]
