import re
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_year(value: int) -> int:
    if value < 1886 or value > date.today().year + 1:
        raise ValueError(
            f"Год выпуска должен быть в диапазоне от 1886 до {date.today().year + 1}"
        )
    return value


class CarFields(BaseModel):
    make: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1886, le=2100)
    vin: str | None = Field(default=None, max_length=17)
    plate_number: str | None = Field(default=None, max_length=24)
    nickname: str | None = Field(default=None, max_length=60)
    body_type: str | None = Field(default=None, max_length=32)
    fuel_type: str = Field(default="АИ-95", min_length=1, max_length=32)
    transmission: str | None = Field(default=None, max_length=32)
    engine_volume_l: Decimal | None = Field(
        default=None, ge=Decimal("0.1"), le=Decimal("20"), decimal_places=1
    )
    power_hp: int | None = Field(default=None, ge=1, le=3000)
    tank_capacity_l: Decimal | None = Field(
        default=None, ge=Decimal("1"), le=Decimal("500"), decimal_places=1
    )
    color: str | None = Field(default=None, max_length=40)

    @field_validator("make", "model")
    @classmethod
    def clean_required(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Поле обязательно для заполнения")
        return cleaned

    @field_validator("year")
    @classmethod
    def validate_year(cls, value: int) -> int:
        return _validate_year(value)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value: str | None) -> str | None:
        cleaned = _clean_optional(value)
        if cleaned is None:
            return None
        cleaned = cleaned.upper()
        if not VIN_RE.fullmatch(cleaned):
            raise ValueError("VIN должен состоять из 17 латинских букв и цифр (без I, O, Q)")
        return cleaned

    @field_validator(
        "plate_number",
        "nickname",
        "body_type",
        "transmission",
        "color",
    )
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("plate_number")
    @classmethod
    def normalize_plate(cls, value: str | None) -> str | None:
        cleaned = _clean_optional(value)
        return cleaned.upper().replace(" ", "") if cleaned else None

    @field_validator("fuel_type")
    @classmethod
    def clean_fuel_type(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Укажите тип топлива")
        return cleaned


class CarCreate(CarFields):
    initial_odometer_km: int = Field(ge=0, le=3_000_000)
    initial_odometer_date: date = Field(default_factory=date.today)


class CarUpdate(BaseModel):
    make: str | None = Field(default=None, min_length=1, max_length=60)
    model: str | None = Field(default=None, min_length=1, max_length=60)
    year: int | None = Field(default=None, ge=1886, le=2100)
    vin: str | None = Field(default=None, max_length=17)
    plate_number: str | None = Field(default=None, max_length=24)
    nickname: str | None = Field(default=None, max_length=60)
    body_type: str | None = Field(default=None, max_length=32)
    fuel_type: str | None = Field(default=None, min_length=1, max_length=32)
    transmission: str | None = Field(default=None, max_length=32)
    engine_volume_l: Decimal | None = Field(
        default=None, ge=Decimal("0.1"), le=Decimal("20"), decimal_places=1
    )
    power_hp: int | None = Field(default=None, ge=1, le=3000)
    tank_capacity_l: Decimal | None = Field(
        default=None, ge=Decimal("1"), le=Decimal("500"), decimal_places=1
    )
    color: str | None = Field(default=None, max_length=40)

    @field_validator("make", "model")
    @classmethod
    def clean_required(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Поле обязательно для заполнения")
        return cleaned

    @field_validator("year")
    @classmethod
    def validate_year(cls, value: int | None) -> int | None:
        return _validate_year(value) if value is not None else None

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value: str | None) -> str | None:
        cleaned = _clean_optional(value)
        if cleaned is None:
            return None
        cleaned = cleaned.upper()
        if not VIN_RE.fullmatch(cleaned):
            raise ValueError("VIN должен состоять из 17 латинских букв и цифр (без I, O, Q)")
        return cleaned

    @field_validator("plate_number")
    @classmethod
    def normalize_plate(cls, value: str | None) -> str | None:
        cleaned = _clean_optional(value)
        return cleaned.upper().replace(" ", "") if cleaned else None

    @field_validator("nickname", "body_type", "transmission", "color")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("fuel_type")
    @classmethod
    def clean_fuel_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Укажите тип топлива")
        return cleaned


class CarOut(BaseModel):
    id: int
    make: str
    model: str
    year: int
    vin: str | None
    plate_number: str | None
    nickname: str | None
    body_type: str | None
    fuel_type: str
    transmission: str | None
    engine_volume_l: float | None
    power_hp: int | None
    tank_capacity_l: float | None
    color: str | None
    current_odometer_km: int | None
    current_odometer_date: date | None
    history_started_at: date | None
    created_at: datetime
