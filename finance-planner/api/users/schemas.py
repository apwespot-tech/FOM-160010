from datetime import date
import re
from typing import Annotated

from django.core.exceptions import ValidationError
from ninja import Schema
from pydantic import AfterValidator, BeforeValidator, ConfigDict, StringConstraints
from pydantic_core import PydanticCustomError

from users.models import is_known_time_zone, UNKNOWN_TIME_ZONE_MESSAGE, User

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 150
USERNAME_CHARACTERS_MESSAGE = "Логин может состоять только из букв, цифр и знаков @ . + - _"
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

# Дата и код валюты нужны схемам всех приложений, в том числе курсам валют, которые от учёта не зависят. Поэтому общие типы
# лежат здесь, рядом со StrictInput: приложение пользователей само ни от кого не зависит
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
CURRENCY_PATTERN = re.compile(r"[A-Z]{3}")
DATE_FORMAT_MESSAGE = "Дата записывается строкой вида 2026-11-18"
MIN_YEAR = 1900
MAX_YEAR = 2999
YEAR_LENGTH = 4
YEAR_RANGE_MESSAGE = f"Год должен быть от {MIN_YEAR} до {MAX_YEAR}"
CURRENCY_FORMAT_MESSAGE = "Код валюты записывается тремя заглавными латинскими буквами"


def check_year_range(year: int) -> None:
    # Следующий месяц и следующая неделя после декабря 9999 года типом date не выражаются, и расчёт бюджета, сводки
    # или правила упал бы ошибкой 500. Поэтому год ограничен разумными для учёта пределами
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise PydanticCustomError("planner_format", YEAR_RANGE_MESSAGE)


def check_date_format(value: object) -> object:
    # Pydantic сам принял бы и число секунд, и дату со временем, поэтому вид строки проверяется заранее
    if not isinstance(value, str) or DATE_PATTERN.fullmatch(value) is None:
        raise PydanticCustomError("planner_format", DATE_FORMAT_MESSAGE)

    check_year_range(int(value[:YEAR_LENGTH]))

    return value


def check_currency_code(value: str) -> str:
    if CURRENCY_PATTERN.fullmatch(value) is None:
        raise PydanticCustomError("planner_format", CURRENCY_FORMAT_MESSAGE)

    return value


PlannerDate = Annotated[date, BeforeValidator(check_date_format)]
CurrencyCode = Annotated[str, AfterValidator(check_currency_code)]


def check_username_characters(username: str) -> str:
    # Валидатор самой модели, а не pattern Pydantic: в движке регулярных выражений Pydantic знак \w шире, чем в Python
    try:
        User.username_validator(username)
    except ValidationError as error:
        raise PydanticCustomError("planner_format", USERNAME_CHARACTERS_MESSAGE) from error

    return username


def check_known_time_zone(time_zone: str) -> str:
    if not is_known_time_zone(time_zone):
        raise PydanticCustomError("planner_rule", UNKNOWN_TIME_ZONE_MESSAGE)

    return time_zone


NEW_USERNAME_CONSTRAINTS = StringConstraints(strip_whitespace=True, min_length=USERNAME_MIN_LENGTH, max_length=USERNAME_MAX_LENGTH)

# Длина и знаки проверяются после нормализации NFKC, как в формах Django: она может удлинить логин и добавить в него пробел.
# BeforeValidator стоит после ограничений длины, поэтому оборачивает их и выполняется раньше, а ошибки длины остаются string_too_*
NewUsername = Annotated[str, NEW_USERNAME_CONSTRAINTS, BeforeValidator(User.normalize_username), AfterValidator(check_username_characters)]
NewPassword = Annotated[str, StringConstraints(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)]
LoginUsername = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
LoginPassword = Annotated[str, StringConstraints(min_length=1)]
RequestedTimeZone = Annotated[str, StringConstraints(strip_whitespace=True)]
KnownTimeZone = Annotated[str, StringConstraints(strip_whitespace=True), AfterValidator(check_known_time_zone)]


class StrictInput(Schema):
    model_config = ConfigDict(extra="forbid")


class RegisterInput(StrictInput):
    username: NewUsername
    password: NewPassword
    time_zone: RequestedTimeZone | None = None


class LoginInput(StrictInput):
    username: LoginUsername
    password: LoginPassword


class ProfileUpdateInput(StrictInput):
    # None значит, что поле не прислали. Тип без None нарочно: явный null не пройдёт проверку строки, а OpenAPI не покажет его допустимым
    time_zone: KnownTimeZone = None


class UserOut(Schema):
    id: int
    username: str
    time_zone: str
