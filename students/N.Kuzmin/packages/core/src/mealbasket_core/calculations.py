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
    title: str = ""

    def __post_init__(self) -> None:
        if self.servings <= 0 or self.base_servings <= 0:
            raise ValueError("Serving counts must be positive")


@dataclass(frozen=True, slots=True)
class ShoppingSource:
    recipe_title: str
    servings: int
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class PurchaseSummary:
    """Amounts paid this week, including packages no longer on hand."""

    ingredient: IngredientSpec
    quantity: Decimal
    available: Decimal
    package_count: int
    cost: Decimal | None
    unpriced: bool = False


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
    package_count: int
    package_quantity: Decimal
    package_cost: Decimal | None
    remaining_package_count: int
    purchased_package_count: int
    purchased_cost: Decimal | None
    purchased_unpriced: bool
    sources: tuple[ShoppingSource, ...]


@dataclass(frozen=True, slots=True)
class ShoppingResult:
    items: tuple[ShoppingItem, ...]
    estimated_total: Decimal
    package_total: Decimal
    purchased_total: Decimal
    remaining_total: Decimal
    weekly_total: Decimal
    unpriced_items: int
    over_budget: bool


@dataclass(frozen=True, slots=True)
class Nutrition:
    kcal: Decimal
    protein: Decimal
    fat: Decimal
    carbs: Decimal
    complete: bool


@dataclass(frozen=True, slots=True)
class _IngredientTotal:
    ingredient: IngredientSpec
    quantity: Fraction
    sources: tuple[ShoppingSource, ...]


def _ingredient_totals(
    recipes: Sequence[PlannedRecipe],
) -> dict[int, _IngredientTotal]:
    amounts: dict[int, tuple[IngredientSpec, Fraction, list[ShoppingSource]]] = {}
    for recipe in recipes:
        serving_ratio = Fraction(recipe.servings, recipe.base_servings)
        for line in recipe.ingredients:
            ingredient = line.ingredient
            previous_ingredient, previous_amount, sources = amounts.get(
                ingredient.id, (ingredient, Fraction(0), [])
            )
            if previous_ingredient != ingredient:
                raise ValueError(
                    f"Conflicting definitions for ingredient {ingredient.id}"
                )
            canonical_quantity = convert_quantity(
                line.quantity, line.unit, ingredient.unit
            )
            total = previous_amount + Fraction(canonical_quantity) * serving_ratio
            sources.append(
                ShoppingSource(
                    recipe_title=recipe.title or "Рецепт",
                    servings=recipe.servings,
                    quantity=_round_half_up(
                        Fraction(canonical_quantity) * serving_ratio, 3
                    ),
                )
            )
            amounts[ingredient.id] = (ingredient, total, sources)
    return {
        ingredient_id: _IngredientTotal(ingredient, quantity, tuple(sources))
        for ingredient_id, (ingredient, quantity, sources) in amounts.items()
    }


def _round_half_up(value: Fraction, places: int) -> Decimal:
    scaled = abs(value) * 10**places
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    if remainder * 2 >= scaled.denominator:
        integer += 1
    signed = -integer if value < 0 else integer
    return Decimal(f"{signed}e-{places}")


def cooking_quantities(
    recipe: PlannedRecipe,
    cooked: Sequence[PlannedRecipe],
    consumed: Mapping[int, Decimal],
) -> dict[int, Decimal]:
    """Charge the difference to the cumulative requirement at stock precision."""
    totals = _ingredient_totals([*cooked, recipe])
    amounts: dict[int, Decimal] = {}
    for line in recipe.ingredients:
        key = line.ingredient.id
        target = Decimal(ceil(totals[key].quantity * 1000)).scaleb(-3)
        amount = target - consumed.get(key, Decimal(0))
        if amount > 0:
            amounts[key] = amount
    return amounts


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


def _package_count(ingredient: IngredientSpec, quantity: Decimal) -> int:
    return (
        ceil(Fraction(quantity) / Fraction(ingredient.price_quantity))
        if quantity
        else 0
    )


def _package_cost(ingredient: IngredientSpec, count: int) -> Decimal | None:
    if not count:
        return _ZERO_COST
    if ingredient.price is None:
        return None
    return _round_half_up(Fraction(ingredient.price) * count, 2)


def _priced_total(costs: Iterable[Decimal | None]) -> Decimal:
    return _round_half_up(
        sum((Fraction(cost) for cost in costs if cost is not None), Fraction()), 2
    )


def _shopping_item(
    ingredient: IngredientSpec,
    amount: Fraction,
    stock: Decimal,
    purchased: Decimal | PurchaseSummary,
    sources: tuple[ShoppingSource, ...],
) -> ShoppingItem:
    applied_stock = min(amount, Fraction(stock))
    to_buy = Decimal(ceil(amount - applied_stock))
    if isinstance(purchased, PurchaseSummary):
        quantity = purchased.quantity
        available = purchased.available
        bought_count = purchased.package_count
        paid = purchased.cost
        unpriced = purchased.unpriced
    else:
        # A quantity alone represents an available purchase at the current price.
        quantity = available = purchased
        bought_count = _package_count(ingredient, quantity)
        paid = _package_cost(ingredient, bought_count)
        unpriced = to_buy > 0 and paid is None
    remaining = Decimal(max(0, ceil(amount - applied_stock - Fraction(available))))
    package_count = _package_count(ingredient, to_buy)
    remaining_package_count = _package_count(ingredient, remaining)
    package_quantity = ingredient.price_quantity * package_count
    return ShoppingItem(
        ingredient_id=ingredient.id,
        name=ingredient.name,
        unit=ingredient.unit,
        required=_round_half_up(amount, 3),
        in_pantry=_round_half_up(applied_stock, 3),
        to_buy=to_buy,
        purchased_quantity=quantity,
        purchased=to_buy > 0 and quantity > 0 and not remaining,
        remaining=remaining,
        estimated_cost=_cost(ingredient, to_buy),
        remaining_cost=_package_cost(ingredient, remaining_package_count),
        package_count=package_count,
        package_quantity=package_quantity,
        package_cost=_package_cost(ingredient, package_count),
        remaining_package_count=remaining_package_count,
        purchased_package_count=bought_count,
        purchased_cost=paid,
        purchased_unpriced=unpriced,
        sources=sources,
    )


def calculate_shopping(
    recipes: Sequence[PlannedRecipe],
    pantry: Mapping[int, Decimal],
    purchased: Mapping[int, Decimal | PurchaseSummary],
    budget: Decimal | None = None,
) -> ShoppingResult:
    """Pantry excludes the part of this week's purchases still available."""
    totals = _ingredient_totals(recipes)
    for key, purchase in purchased.items():
        if isinstance(purchase, PurchaseSummary) and key not in totals:
            totals[key] = _IngredientTotal(purchase.ingredient, Fraction(), ())
    amounts = sorted(
        totals.values(),
        key=lambda row: (row.ingredient.name.casefold(), row.ingredient.id),
    )
    items = tuple(
        _shopping_item(
            total.ingredient,
            total.quantity,
            pantry.get(total.ingredient.id, Decimal(0)),
            purchased.get(total.ingredient.id, Decimal(0)),
            total.sources,
        )
        for total in amounts
    )
    estimated_total = _priced_total(item.estimated_cost for item in items)
    package_total = _priced_total(item.package_cost for item in items)
    purchased_total = _priced_total(item.purchased_cost for item in items)
    remaining_total = _priced_total(item.remaining_cost for item in items)
    weekly_total = _priced_total((purchased_total, remaining_total))
    return ShoppingResult(
        items=items,
        estimated_total=estimated_total,
        package_total=package_total,
        purchased_total=purchased_total,
        remaining_total=remaining_total,
        weekly_total=weekly_total,
        unpriced_items=sum(
            item.purchased_unpriced
            or (item.remaining > 0 and item.remaining_cost is None)
            for item in items
        ),
        over_budget=budget is not None and weekly_total > budget,
    )


def calculate_nutrition(recipes: Sequence[PlannedRecipe]) -> Nutrition:
    """Sum known nutrients using values per 100 g/ml or per piece."""
    totals = [Fraction(0) for _ in range(4)]
    complete = True
    for total in _ingredient_totals(recipes).values():
        ingredient, amount = total.ingredient, total.quantity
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
