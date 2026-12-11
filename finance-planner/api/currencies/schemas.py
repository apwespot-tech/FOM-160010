from datetime import date
from decimal import Decimal
from typing import Annotated

from ninja import Schema
from pydantic import PlainSerializer, WithJsonSchema

from currencies.models import RATE_DECIMAL_PLACES

RATE_QUANTUM = Decimal(1).scaleb(-RATE_DECIMAL_PLACES)
RATE_VALUE_JSON_SCHEMA = {"type": "string", "pattern": r"^[0-9]{1,8}\.[0-9]{4}$", "description": "Рублей за номинал", "examples": ["83.3782"]}


def format_rate_value(value: Decimal) -> str:
    # Курс уходит строкой с четырьмя знаками после точки, как его публикует Банк России: float исказил бы его
    return str(value.quantize(RATE_QUANTUM))


RateValueOut = Annotated[Decimal, PlainSerializer(format_rate_value, return_type=str), WithJsonSchema(RATE_VALUE_JSON_SCHEMA)]


class ExchangeRateOut(Schema):
    currency: str
    date: date
    nominal: int
    value: RateValueOut


class ExchangeRateListOut(Schema):
    items: list[ExchangeRateOut]
