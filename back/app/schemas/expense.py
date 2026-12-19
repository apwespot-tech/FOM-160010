from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ExpenseCategory

MAX_MONEY = Decimal("9999999999.99")


class ManualExpenseCreate(BaseModel):
    car_id: int
    expense_date: date
    category: ExpenseCategory
    amount: Decimal = Field(gt=0, le=MAX_MONEY, decimal_places=2)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ManualExpenseUpdate(BaseModel):
    expense_date: date | None = None
    category: ExpenseCategory | None = None
    amount: Decimal | None = Field(default=None, gt=0, le=MAX_MONEY, decimal_places=2)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ExpenseOut(BaseModel):
    id: int
    car_id: int
    expense_date: date
    category: ExpenseCategory
    amount: float
    note: str | None
    source_type: Literal["manual", "fuel", "maintenance"]
    source_id: int | None
    is_editable: bool
    created_at: datetime
