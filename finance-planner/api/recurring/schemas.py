from datetime import date, datetime
from typing import Annotated, Literal

from ninja import Schema
from pydantic import ConfigDict, Field, StringConstraints

from ledger.models import MONTH_DAY_RANGE, RULE_NAME_MAX_LENGTH
from ledger.schemas import MoneyOut, PositiveAmount, StrictFlag, StrictId, TEXT_CHARACTER_CHECK
from users.schemas import PlannerDate, StrictInput

RULE_EXAMPLE = {
    "name": "Аренда квартиры",
    "account_id": 3,
    "category_id": 6,
    "amount": "35000.00",
    "frequency": "monthly",
    "day": 31,
    "start_date": "2026-12-01",
}

RuleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=RULE_NAME_MAX_LENGTH), TEXT_CHARACTER_CHECK]
# Верхняя граница здесь общая для месяца, а для недели свою границу 7 проверяет сервис
RuleDay = Annotated[int, Field(strict=True, ge=MONTH_DAY_RANGE[0], le=MONTH_DAY_RANGE[1])]
RuleFrequencyValue = Literal["monthly", "weekly"]


class RecurringRuleCreateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [RULE_EXAMPLE]})

    name: RuleName
    account_id: StrictId
    category_id: StrictId
    amount: PositiveAmount
    frequency: RuleFrequencyValue
    day: RuleDay
    start_date: PlannerDate
    end_date: PlannerDate | None = None


class RecurringRuleUpdateInput(StrictInput):
    model_config = ConfigDict(json_schema_extra={"examples": [{"amount": "36000.00"}, {"is_active": False}, {"end_date": None}]})

    # None значит, что поле не прислали. Только у конца срока явный null допустим: он делает правило бессрочным
    name: RuleName = None
    account_id: StrictId = None
    category_id: StrictId = None
    amount: PositiveAmount = None
    end_date: PlannerDate | None = None
    is_active: StrictFlag = None


class RecurringRuleOut(Schema):
    id: int
    name: str
    account_id: int
    category_id: int
    kind: str
    amount: MoneyOut
    frequency: str
    day: int
    start_date: date
    end_date: date | None
    is_active: bool
    next_date: date | None
    created_at: datetime


class RecurringRuleListOut(Schema):
    items: list[RecurringRuleOut]
