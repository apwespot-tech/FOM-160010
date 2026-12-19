from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

MAX_VOLUME = Decimal("999999.99")
MAX_MONEY = Decimal("9999999999.99")


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class FuelCreate(BaseModel):
    reading_date: date
    odometer_km: int = Field(ge=0, le=3_000_000)
    volume_l: Decimal = Field(gt=0, le=MAX_VOLUME, decimal_places=2)
    total_cost: Decimal = Field(ge=0, le=MAX_MONEY, decimal_places=2)
    is_full_tank: bool = True
    fuel_type: str | None = Field(default=None, max_length=32)
    station: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=500)
    acknowledge_warnings: bool = False

    @field_validator("fuel_type", "station", "note")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class FuelUpdate(BaseModel):
    reading_date: date | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=3_000_000)
    volume_l: Decimal | None = Field(
        default=None, gt=0, le=MAX_VOLUME, decimal_places=2
    )
    total_cost: Decimal | None = Field(
        default=None, ge=0, le=MAX_MONEY, decimal_places=2
    )
    is_full_tank: bool | None = None
    fuel_type: str | None = Field(default=None, max_length=32)
    station: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=500)
    acknowledge_warnings: bool = False

    @field_validator("fuel_type", "station", "note")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class FuelEntryOut(BaseModel):
    id: int
    car_id: int
    odometer_reading_id: int
    reading_date: date
    odometer_km: int
    volume_l: float
    total_cost: float
    price_per_l: float | None
    is_full_tank: bool
    fuel_type: str | None
    station: str | None
    note: str | None
    created_at: datetime


class ConsumptionSegmentOut(BaseModel):
    start_fuel_id: int
    end_fuel_id: int
    start_date: date
    end_date: date
    start_odometer_km: int
    end_odometer_km: int
    distance_km: int
    volume_l: float
    cost: float
    l_per_100km: float
    cost_per_km: float


class ConsumptionOut(BaseModel):
    average_l_per_100km: float | None
    latest_l_per_100km: float | None
    average_cost_per_km: float | None
    segment_count: int
    segments: list[ConsumptionSegmentOut]
    reason: str | None
    assumptions: list[str]
