from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import OdometerSource


class OdometerReadingCreate(BaseModel):
    reading_date: date
    value_km: int = Field(ge=0, le=3_000_000)
    note: str | None = Field(default=None, max_length=500)
    acknowledge_warnings: bool = False

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class OdometerCorrectionCreate(BaseModel):
    value_km: int = Field(ge=0, le=3_000_000)
    reason: str = Field(min_length=2, max_length=255)
    acknowledge_warnings: bool = False

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Укажите причину корректировки (минимум 2 символа)")
        return cleaned


class CorrectionOut(BaseModel):
    id: int
    old_value_km: int
    new_value_km: int
    reason: str
    corrected_at: datetime


class LinkedEntryOut(BaseModel):
    kind: Literal["fuel", "maintenance"]
    id: int
    title: str


class OdometerReadingOut(BaseModel):
    id: int
    car_id: int
    reading_date: date
    value_km: int
    source: OdometerSource
    note: str | None
    created_at: datetime
    updated_at: datetime
    linked_entry: LinkedEntryOut | None = None
    corrections: list[CorrectionOut] = []
