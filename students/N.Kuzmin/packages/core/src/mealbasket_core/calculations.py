from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import ceil

from mealbasket_core.units import Unit, convert_quantity

_ZERO_COST = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class IngredientSpec:
    id: int
    name: str
    unit: Unit
    price: Decimal | None = None
    price_quantity: Decimal = Decimal(1)
    kcal: Decimal | None = None
    protein: Decimal | None = None
    fat: Decimal | None = None
    carbs: Decimal | None = None

    def __post_init__(self) -> None:
        if self.unit not in (Unit.G, Unit.ML, Unit.PCS):
            raise ValueError("Ingredient units must be g, ml or pcs")
        if not self.price_quantity.is_finite() or self.price_quantity <= 0:
            raise ValueError(
                "The quantity used for pricing must be positive and finite"
            )


@dataclass(frozen=True, slots=True)
class RecipeLine:
    ingredient: IngredientSpec
    quantity: Decimal
    unit: Unit

    def __post_init__(self) -> None:
        if not self.quantity.is_finite() or self.quantity <= 0:
            raise ValueError("Recipe line quantities must be positive and finite")


@dataclass(frozen=True, slots=True)
class PlannedRecipe:
    servings: int
    base_servings: int
    ingredients: Sequence[RecipeLine]

    def __post_init__(self) -> None:
        if self.servings <= 0 or self.base_servings <= 0:
            raise ValueError("Serving counts must be positive")


@dataclass(frozen=True, slots=True)
class ShoppingItem:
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


@dataclass(frozen=True, slots=True)
class ShoppingResult:
    items: tuple[ShoppingItem, ...]
    estimated_total: Decimal
    remaining_total: Decimal
    unpriced_items: int
    over_budget: bool


@dataclass(frozen=True, slots=True)
class Nutrition:
    kcal: Decimal
    protein: Decimal
    fat: Decimal
    carbs: Decimal
    complete: bool


def _ingredient_totals(
    recipes: Sequence[PlannedRecipe],
) -> dict[int, tuple[IngredientSpec, Fraction]]:
    amounts: dict[int, tuple[IngredientSpec, Fraction]] = {}
    for recipe in recipes:
        serving_ratio = Fraction(recipe.servings, recipe.base_servings)
        for line in recipe.ingredients:
            ingredient = line.ingredient
            previous_ingredient, previous_amount = amounts.get(
                ingredient.id, (ingredient, Fraction(0))
            )
            if previous_ingredient != ingredient:
                raise ValueError(
                    f"Conflicting definitions for ingredient {ingredient.id}"
                )
            canonical_quantity = convert_quantity(
                line.quantity, line.unit, ingredient.unit
            )
            total = previous_amount + Fraction(canonical_quantity) * serving_ratio
            amounts[ingredient.id] = (ingredient, total)
    return amounts


def _round_half_up(value: Fraction, places: int) -> Decimal:
    scaled = abs(value) * 10**places
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    if remainder * 2 >= scaled.denominator:
        integer += 1
    signed = -integer if value < 0 else integer
    return Decimal(f"{signed}e-{places}")


def _cost(ingredient: IngredientSpec, quantity: Decimal) -> Decimal | None:
    if not quantity:
        return _ZERO_COST
    if ingredient.price is None:
        return None
    price = (
        Fraction(ingredient.price)
        * Fraction(quantity)
        / Fraction(ingredient.price_quantity)
    )
    return _round_half_up(price, 2)


def _priced_total(costs: Iterable[Decimal | None]) -> Decimal:
    return _round_half_up(
        sum((Fraction(cost) for cost in costs if cost is not None), Fraction()), 2
    )


def _shopping_item(
    ingredient: IngredientSpec,
    amount: Fraction,
    stock: Decimal,
    purchased: Decimal,
) -> ShoppingItem:
    applied_stock = min(amount, Fraction(stock))
    to_buy = Decimal(ceil(amount - applied_stock))
    remaining = max(Decimal(0), to_buy - purchased)
    return ShoppingItem(
        ingredient_id=ingredient.id,
        name=ingredient.name,
        unit=ingredient.unit,
        required=_round_half_up(amount, 3),
        in_pantry=_round_half_up(applied_stock, 3),
        to_buy=to_buy,
        purchased_quantity=purchased,
        purchased=to_buy > 0 and not remaining,
        remaining=remaining,
        estimated_cost=_cost(ingredient, to_buy),
        remaining_cost=_cost(ingredient, remaining),
    )


def calculate_shopping(
    recipes: Sequence[PlannedRecipe],
    pantry: Mapping[int, Decimal],
    purchased: Mapping[int, Decimal],
    budget: Decimal | None = None,
) -> ShoppingResult:
    """Apply canonical stock and budget to the exact total quantity needed per ingredient."""
    amounts = sorted(
        _ingredient_totals(recipes).values(),
        key=lambda row: (row[0].name.casefold(), row[0].id),
    )
    items = tuple(
        _shopping_item(
            ingredient,
            amount,
            pantry.get(ingredient.id, Decimal(0)),
            purchased.get(ingredient.id, Decimal(0)),
        )
        for ingredient, amount in amounts
    )
    estimated_total = _priced_total(item.estimated_cost for item in items)
    remaining_total = _priced_total(item.remaining_cost for item in items)
    return ShoppingResult(
        items=items,
        estimated_total=estimated_total,
        remaining_total=remaining_total,
        unpriced_items=sum(item.estimated_cost is None for item in items),
        over_budget=budget is not None and estimated_total > budget,
    )


def calculate_nutrition(recipes: Sequence[PlannedRecipe]) -> Nutrition:
    """Sum known nutrients using values per 100 g/ml or per piece."""
    totals = [Fraction(0) for _ in range(4)]
    complete = True
    for ingredient, amount in _ingredient_totals(recipes).values():
        scale = amount if ingredient.unit == Unit.PCS else amount / 100
        values = (ingredient.kcal, ingredient.protein, ingredient.fat, ingredient.carbs)
        for index, value in enumerate(values):
            if value is None:
                complete = False
            else:
                totals[index] += Fraction(value) * scale
    kcal, protein, fat, carbs = (_round_half_up(total, 2) for total in totals)
    return Nutrition(
        kcal=kcal, protein=protein, fat=fat, carbs=carbs, complete=complete
    )
