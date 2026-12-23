import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from mealbasket_core import Unit
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)


def no_null_characters(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Текст не может содержать нулевой символ")
    return value


def canonical_unit(value: Unit) -> Unit:
    if value not in (Unit.G, Unit.ML, Unit.PCS):
        raise ValueError("Используйте г, мл или шт. в качестве базовой единицы")
    return value


def iso_date(value: object) -> object:
    if isinstance(value, date) or (
        isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
    ):
        return value
    raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД")


def monday(value: date) -> date:
    if value.weekday() != 0:
        raise ValueError("Начало недели должно приходиться на понедельник")
    if value.year == 9999:
        raise ValueError("Укажите начало недели до 9999 года")
    return value


def reject_boolean(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("Укажите числовое значение")
    return value


class Meal(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"


class Diet(StrEnum):
    ANY = "any"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"


CalendarDate = Annotated[date, BeforeValidator(iso_date)]
WeekStart = Annotated[CalendarDate, AfterValidator(monday)]
SearchTerm = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=160),
    AfterValidator(no_null_characters),
]
IngredientName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(no_null_characters),
]
RecipeTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=160),
    AfterValidator(no_null_characters),
]
Description = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2000),
    AfterValidator(no_null_characters),
]
Instruction = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(no_null_characters),
]
CanonicalUnit = Annotated[Unit, AfterValidator(canonical_unit)]
RecordId = Annotated[
    int, BeforeValidator(reject_boolean), Field(gt=0, le=2_147_483_647)
]
Servings = Annotated[int, BeforeValidator(reject_boolean), Field(ge=1, le=100)]
Minutes = Annotated[int, BeforeValidator(reject_boolean), Field(ge=1, le=1440)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=3)]
PositiveAmount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
NutrientAmount = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=3)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CredentialsInput(InputModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[SecretStr, Field(min_length=8, max_length=128)]


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    household_size: int


class HouseholdInput(InputModel):
    household_size: Servings


class AuthRead(BaseModel):
    token: str
    user: UserRead


class IngredientInput(InputModel):
    name: IngredientName
    unit: CanonicalUnit
    price: Money | None = None
    price_quantity: PositiveAmount = Decimal(1)
    kcal: NutrientAmount | None = None
    protein: NutrientAmount | None = None
    fat: NutrientAmount | None = None
    carbs: NutrientAmount | None = None


class IngredientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    unit: Unit
    price: Decimal | None
    price_quantity: Decimal
    kcal: Decimal | None
    protein: Decimal | None
    fat: Decimal | None
    carbs: Decimal | None


class IngredientPriceInput(InputModel):
    price: Money | None = None
    price_quantity: PositiveAmount = Decimal(1)

    @model_validator(mode="after")
    def has_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Укажите цену или её расчётное количество")
        return self


class RecipeLineInput(InputModel):
    ingredient_id: RecordId
    quantity: PositiveAmount
    unit: Unit


class RecipeInput(InputModel):
    title: RecipeTitle
    description: Description = ""
    meal: Meal
    diet: Diet = Diet.ANY
    minutes: Minutes
    servings: Servings
    instructions: Annotated[list[Instruction], Field(min_length=1, max_length=40)]
    ingredients: Annotated[list[RecipeLineInput], Field(min_length=1, max_length=60)]

    @model_validator(mode="after")
    def unique_ingredients(self) -> Self:
        ingredient_ids = {line.ingredient_id for line in self.ingredients}
        if len(ingredient_ids) != len(self.ingredients):
            raise ValueError("Каждый ингредиент указывается в рецепте один раз")
        return self


class RecipeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    meal: Meal
    diet: Diet
    minutes: int
    servings: int
    cover: str | None
    kcal_per_serving: Decimal | None = None
    estimated_cost_per_serving: Decimal | None = None
    ingredient_ids: list[int] = Field(default_factory=list)
    ingredient_quantities: dict[int, Decimal] = Field(default_factory=dict)


class RecipeLineRead(BaseModel):
    ingredient_id: int
    name: str
    quantity: Decimal
    unit: Unit


class RecipeRead(RecipeSummary):
    instructions: list[str]
    ingredients: list[RecipeLineRead]


class PantryInput(InputModel):
    quantity: Amount
    unit: Unit


class PantryRead(BaseModel):
    ingredient_id: int
    quantity: Decimal
    unit: Unit


class WeekSettingsInput(InputModel):
    budget: Money | None = None
    diet: Diet = Diet.ANY
    household_size: Servings | None = None
    excluded_ingredient_ids: Annotated[
        list[RecordId], Field(max_length=100, default_factory=list)
    ]

    @model_validator(mode="after")
    def unique_exclusions(self) -> Self:
        if len(set(self.excluded_ingredient_ids)) != len(self.excluded_ingredient_ids):
            raise ValueError("Исключаемые ингредиенты не должны повторяться")
        return self


class EntryInput(InputModel):
    recipe_id: RecordId
    servings: Servings


class MoveEntryInput(InputModel):
    target_date: CalendarDate
    target_meal: Meal


class CookedInput(InputModel):
    cooked: Annotated[bool, Field(strict=True)]


class BatchEntryInput(EntryInput):
    date: CalendarDate
    meal: Meal


class SuggestionInput(InputModel):
    estimated_total: Annotated[Decimal, Field(ge=0, decimal_places=2, max_digits=36)]
    budget: Money | None
    unpriced_items: Annotated[int, Field(ge=0)]


class BatchInput(InputModel):
    entries: Annotated[list[BatchEntryInput], Field(min_length=1, max_length=21)]
    suggestion: SuggestionInput | None = None

    @model_validator(mode="after")
    def unique_slots(self) -> Self:
        slots = {(entry.date, entry.meal) for entry in self.entries}
        if len(slots) != len(self.entries):
            raise ValueError("Приём пищи можно назначить только один раз")
        return self


class EntryRead(BaseModel):
    id: int
    date: date
    meal: Meal
    recipe: RecipeSummary
    servings: int
    cooked: bool = False


class NutritionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kcal: Decimal
    protein: Decimal
    fat: Decimal
    carbs: Decimal
    complete: bool


class ViolationRead(BaseModel):
    entry_id: int
    reason: Literal["diet", "ingredient"]


class WeekRead(BaseModel):
    week_start: date
    budget: Decimal | None
    diet: Diet
    excluded_ingredient_ids: list[int]
    entries: list[EntryRead]
    nutrition: NutritionRead
    daily_nutrition: dict[date, NutritionRead]
    violations: list[ViolationRead]


class PurchaseInput(InputModel):
    purchased: Annotated[bool, Field(strict=True)]


class CustomItemInput(InputModel):
    name: IngredientName


class CustomItemUpdate(InputModel):
    checked: Annotated[bool, Field(strict=True)]


class CustomItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    checked: bool


class ShoppingSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recipe_title: str
    servings: int
    quantity: Decimal


class ShoppingItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingredient_id: int
    name: str
    unit: Unit
    required: Decimal
    in_pantry: Decimal
    to_buy: Decimal
    purchased_quantity: Decimal
    purchased: bool
    remaining: Decimal
    estimated_cost: Decimal | None
    remaining_cost: Decimal | None
    package_count: int
    package_quantity: Decimal
    package_cost: Decimal | None
    remaining_package_count: int
    purchased_package_count: int
    purchased_cost: Decimal | None
    purchased_unpriced: bool
    sources: list[ShoppingSourceRead]


class ShoppingRead(BaseModel):
    week_start: date
    budget: Decimal | None
    items: list[ShoppingItemRead]
    custom_items: list[CustomItemRead]
    estimated_total: Decimal
    package_total: Decimal
    purchased_total: Decimal
    remaining_total: Decimal
    weekly_total: Decimal
    unpriced_items: int
    over_budget: bool
