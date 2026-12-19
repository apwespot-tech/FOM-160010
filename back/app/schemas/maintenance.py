from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ScheduleStatus

MAX_MONEY = Decimal("9999999999.99")


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class RuleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    interval_km: int | None = Field(default=None, ge=1, le=1_000_000)
    interval_months: int | None = Field(default=None, ge=1, le=240)
    baseline_date: date
    baseline_odometer_km: int = Field(ge=0, le=3_000_000)
    is_active: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Укажите название регламента")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def check_intervals(self) -> "RuleCreate":
        if self.interval_km is None and self.interval_months is None:
            raise ValueError("Укажите интервал по пробегу или по времени")
        return self


class RuleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    interval_km: int | None = Field(default=None, ge=1, le=1_000_000)
    interval_months: int | None = Field(default=None, ge=1, le=240)
    baseline_date: date | None = None
    baseline_odometer_km: int | None = Field(default=None, ge=0, le=3_000_000)
    is_active: bool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Укажите название регламента")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    car_id: int
    title: str
    description: str | None
    interval_km: int | None
    interval_months: int | None
    baseline_date: date
    baseline_odometer_km: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RecordCreate(BaseModel):
    reading_date: date
    odometer_km: int = Field(ge=0, le=3_000_000)
    title: str = Field(min_length=1, max_length=160)
    works: str = Field(min_length=1, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)
    maintenance_rule_id: int | None = None
    cost: Decimal | None = Field(default=None, gt=0, le=MAX_MONEY, decimal_places=2)
    acknowledge_warnings: bool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Укажите название работы")
        return cleaned

    @field_validator("works")
    @classmethod
    def clean_works(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Опишите выполненные работы")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class RecordUpdate(BaseModel):
    reading_date: date | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=3_000_000)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    works: str | None = Field(default=None, min_length=1, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)
    maintenance_rule_id: int | None = None
    cost: Decimal | None = Field(default=None, gt=0, le=MAX_MONEY, decimal_places=2)
    acknowledge_warnings: bool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Укажите название работы")
        return cleaned

    @field_validator("works")
    @classmethod
    def clean_works(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Опишите выполненные работы")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class RecordOut(BaseModel):
    id: int
    car_id: int
    maintenance_rule_id: int | None
    rule_title: str | None
    reading_date: date
    odometer_km: int
    title: str
    works: str
    note: str | None
    cost: float | None
    expense_id: int | None
    odometer_reading_id: int
    created_at: datetime
    updated_at: datetime


class MileageTriggerOut(BaseModel):
    due_km: int
    remaining_km: int
    progress_percent: float
    status: ScheduleStatus
    forecast_due_date: date | None


class TimeTriggerOut(BaseModel):
    due_date: date
    remaining_days: int
    progress_percent: float
    status: ScheduleStatus


class ScheduleItemOut(BaseModel):
    rule_id: int
    car_id: int
    car_name: str
    title: str
    description: str | None
    is_active: bool
    anchor_date: date
    anchor_odometer_km: int
    current_odometer_km: int
    interval_km: int | None
    interval_months: int | None
    mileage: MileageTriggerOut | None
    time: TimeTriggerOut | None
    status: ScheduleStatus
    primary_trigger: Literal["mileage", "time"] | None
    effective_due_date: date | None
    progress_percent: float
    min_remaining_fraction: float
