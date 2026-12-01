from datetime import date
import re
from typing import Annotated

from ninja import Schema
from pydantic import BeforeValidator, ConfigDict, PlainSerializer, WithJsonSchema
from pydantic_core import PydanticCustomError

from ledger.schemas import MoneyOut, PositiveAmount, StrictId
from users.schemas import StrictInput

MONTH_PATTERN = re.compile(r"([0-9]{4})-([0-9]{2})")
MONTH_FORMAT_MESSAGE = "Месяц записывается строкой вида 2026-11"
MONTH_JSON_SCHEMA = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}$", "examples": ["2026-11"]}
BUDGET_EXAMPLE = {"category_id": 4, "month": "2026-11", "limit_amount": "20000.00"}


def parse_month(value: object) -> object:
    # Месяц приходит строкой ГГГГ-ММ и хранится первым числом месяца, как требует ограничение таблицы бюджетов
    match = MONTH_PATTERN.fullmatch(value) if isinstance(value, str) else None

    if match is None:
        raise PydanticCustomError("planner_format", MONTH_FORMAT_MESSAGE)

    year_text, month_text = match.groups()

    try:
        return date(int(year_text), int(month_text), 1)
    except ValueError as error:
        raise PydanticCustomError("planner_format", MONTH_FORMAT_MESSAGE) from error


def format_month(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


PlannerMonth = Annotated[date, BeforeValidator(parse_month), WithJsonSchema(MONTH_JSON_SCHEMA)]
MonthOut = Annotated[date, PlainSerializer(format_month, return_type=str), WithJsonSchema(MONTH_JSON_SCHEMA)]


class BudgetCreateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [BUDGET_EXAMPLE]})

    category_id: StrictId
    month: PlannerMonth
    limit_amount: PositiveAmount


class BudgetUpdateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [{"limit_amount": "25000.00"}]})

    # None значит, что поле не прислали. Тип без None нарочно: явный null не пройдёт проверку суммы
    limit_amount: PositiveAmount = None


class BudgetCopyInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [{"source_month": "2026-10", "target_month": "2026-11"}]})

    source_month: PlannerMonth
    target_month: PlannerMonth


class BudgetOut(Schema):
    id: int
    category_id: int
    month: MonthOut
    limit_amount: MoneyOut
    spent_amount: MoneyOut
    remaining_amount: MoneyOut
    is_exceeded: bool


class BudgetMonthOut(Schema):
    month: MonthOut
    items: list[BudgetOut]


class BudgetListOut(Schema):
    items: list[BudgetOut]
