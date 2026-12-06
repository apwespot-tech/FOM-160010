from datetime import date, datetime
from decimal import Decimal
import re
from typing import Annotated

from ninja import Schema
from pydantic import BeforeValidator, ConfigDict, Field, PlainSerializer, StringConstraints, WithJsonSchema
from pydantic_core import PydanticCustomError

from ledger.schemas import check_positive_amount_format, MoneyOut, PositiveAmount, StrictId, TEXT_CHARACTER_CHECK
from planning.models import GOAL_NAME_MAX_LENGTH
from users.schemas import check_year_range, PlannerDate, StrictInput

MONTH_PATTERN = re.compile(r"([0-9]{4})-([0-9]{2})")
MONTH_FORMAT_MESSAGE = "Месяц записывается строкой вида 2026-11"
MONTH_JSON_SCHEMA = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}$", "examples": ["2026-11"]}
BUDGET_EXAMPLE = {"category_id": 4, "month": "2026-11", "limit_amount": "20000.00"}
GOAL_EXAMPLE = {"name": "Отпуск", "target_amount": "120000.00", "deadline": "2027-06-01", "account_id": 5}
NON_NEGATIVE_AMOUNT_JSON_SCHEMA = {
    "type": "string",
    "pattern": r"^[0-9]{1,12}(\.[0-9]{1,2})?$",
    "description": "Не меньше нуля",
    "examples": ["0.00"],
}


def parse_month(value: object) -> object:
    # Месяц приходит строкой ГГГГ-ММ и хранится первым числом месяца, как требует ограничение таблицы бюджетов
    match = MONTH_PATTERN.fullmatch(value) if isinstance(value, str) else None

    if match is None:
        raise PydanticCustomError("planner_format", MONTH_FORMAT_MESSAGE)

    year_text, month_text = match.groups()
    check_year_range(int(year_text))

    try:
        return date(int(year_text), int(month_text), 1)
    except ValueError as error:
        raise PydanticCustomError("planner_format", MONTH_FORMAT_MESSAGE) from error


def format_month(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


PlannerMonth = Annotated[date, BeforeValidator(parse_month), WithJsonSchema(MONTH_JSON_SCHEMA)]
MonthOut = Annotated[date, PlainSerializer(format_month, return_type=str), WithJsonSchema(MONTH_JSON_SCHEMA)]
# Тот же шаблон суммы без минуса, что у положительной суммы, но ноль допустим: накоплено может быть ещё ничего
NonNegativeAmount = Annotated[Decimal, Field(ge=0), BeforeValidator(check_positive_amount_format), WithJsonSchema(NON_NEGATIVE_AMOUNT_JSON_SCHEMA)]
GoalName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=GOAL_NAME_MAX_LENGTH), TEXT_CHARACTER_CHECK]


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


class GoalCreateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [GOAL_EXAMPLE]})

    name: GoalName
    target_amount: PositiveAmount
    deadline: PlannerDate
    account_id: StrictId | None = None
    saved_amount: NonNegativeAmount = Decimal("0")


class GoalUpdateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [{"target_amount": "150000.00"}, {"account_id": None, "saved_amount": "30000.00"}]})

    # None значит, что поле не прислали. Только у счёта явный null допустим: он отвязывает счёт от цели
    name: GoalName = None
    target_amount: PositiveAmount = None
    deadline: PlannerDate = None
    account_id: StrictId | None = None
    saved_amount: NonNegativeAmount = None


class GoalOut(Schema):
    id: int
    name: str
    target_amount: MoneyOut
    deadline: date
    account_id: int | None
    saved_amount: MoneyOut
    current_amount: MoneyOut
    remaining_amount: MoneyOut
    progress_percent: int
    months_left: int
    monthly_amount: MoneyOut
    is_reached: bool
    is_overdue: bool
    created_at: datetime


class GoalListOut(Schema):
    items: list[GoalOut]


class CategoryExpenseOut(Schema):
    category_id: int
    amount: MoneyOut


class SummaryOut(Schema):
    date_from: date
    date_to: date
    total_balance: MoneyOut
    income_total: MoneyOut
    expense_total: MoneyOut
    expenses_by_category: list[CategoryExpenseOut]
    exchange_difference: MoneyOut
    budgets: list[BudgetOut]
    goals: list[GoalOut]
