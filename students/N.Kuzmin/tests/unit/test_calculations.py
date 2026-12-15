from decimal import Decimal, localcontext

import pytest
from mealbasket_core import (
    IncompatibleUnitError,
    IngredientSpec,
    Nutrition,
    PlannedRecipe,
    RecipeLine,
    Unit,
    calculate_nutrition,
    calculate_shopping,
    convert_quantity,
)


@pytest.mark.parametrize(
    ("quantity", "source", "target", "expected"),
    [
        ("0.75", Unit.KG, Unit.G, "750"),
        ("125", Unit.G, Unit.KG, "0.125"),
        ("1.25", Unit.L, Unit.ML, "1250"),
        ("250", Unit.ML, Unit.L, "0.25"),
        ("2", Unit.PCS, Unit.PCS, "2"),
    ],
)
def test_converts_compatible_units(
    quantity: str, source: Unit, target: Unit, expected: str
) -> None:
    assert convert_quantity(Decimal(quantity), source, target) == Decimal(expected)


@pytest.mark.parametrize(
    ("source", "target"), [(Unit.G, Unit.L), (Unit.PCS, Unit.G), (Unit.ML, Unit.PCS)]
)
def test_rejects_incompatible_unit_dimensions(source: Unit, target: Unit) -> None:
    with pytest.raises(IncompatibleUnitError, match=f"{source} to {target}"):
        convert_quantity(Decimal(1), source, target)


def test_combines_ingredients_before_rounding_and_applies_pantry_and_purchases() -> (
    None
):
    rice = IngredientSpec(1, "Рис", Unit.G, Decimal(140), Decimal(1000))
    recipes = [
        PlannedRecipe(3, 2, [RecipeLine(rice, Decimal("0.3"), Unit.KG)]),
        PlannedRecipe(1, 1, [RecipeLine(rice, Decimal(125), Unit.G)]),
    ]

    result = calculate_shopping(
        recipes,
        pantry={1: Decimal("174.75")},
        purchased={1: Decimal(400)},
        budget=Decimal("56.13"),
    )

    (item,) = result.items
    assert (item.ingredient_id, item.name, item.unit) == (1, "Рис", Unit.G)
    assert item.required == Decimal(575)
    assert item.in_pantry == Decimal("174.75")
    assert item.to_buy == Decimal(401)
    assert item.purchased_quantity == Decimal(400)
    assert not item.purchased
    assert item.remaining == Decimal(1)
    assert item.estimated_cost == result.estimated_total == Decimal("56.14")
    assert item.remaining_cost == result.remaining_total == Decimal("0.14")
    assert result.unpriced_items == 0
    assert result.over_budget


def test_fractional_servings_do_not_round_each_meal_up() -> None:
    apple = IngredientSpec(1, "Яблоко", Unit.PCS, Decimal(25))
    recipe = PlannedRecipe(1, 3, [RecipeLine(apple, Decimal(2), Unit.PCS)])

    (item,) = calculate_shopping([recipe, recipe, recipe], {}, {}).items

    assert item.required == item.to_buy == Decimal(2)
    assert item.estimated_cost == Decimal("50.00")


def test_excess_pantry_covers_the_entire_requirement() -> None:
    milk = IngredientSpec(1, "Молоко", Unit.ML)
    recipe = PlannedRecipe(1, 3, [RecipeLine(milk, Decimal("0.6"), Unit.L)])

    result = calculate_shopping([recipe], {1: Decimal(500)}, {1: Decimal(150)})

    (item,) = result.items
    assert item.in_pantry == item.required == Decimal(200)
    assert item.to_buy == item.remaining == Decimal(0)
    assert item.purchased_quantity == Decimal(150)
    assert not item.purchased
    assert item.estimated_cost == result.estimated_total == Decimal(0)
    assert result.unpriced_items == 0


def test_recipe_unit_must_match_ingredient_dimension() -> None:
    salt = IngredientSpec(1, "Соль", Unit.G)
    recipe = PlannedRecipe(1, 1, [RecipeLine(salt, Decimal(2), Unit.ML)])

    with pytest.raises(IncompatibleUnitError):
        calculate_shopping([recipe], {}, {})


def test_prices_round_per_line_and_missing_prices_do_not_hide_known_costs() -> None:
    carrot = IngredientSpec(1, "Морковь", Unit.G, Decimal(5), Decimal(1000))
    potato = IngredientSpec(2, "Картофель", Unit.G, Decimal(10), Decimal(2000))
    onion = IngredientSpec(3, "Лук", Unit.PCS)
    recipe = PlannedRecipe(
        1,
        1,
        [
            RecipeLine(carrot, Decimal(1), Unit.G),
            RecipeLine(potato, Decimal(1), Unit.G),
            RecipeLine(onion, Decimal(1), Unit.PCS),
        ],
    )

    result = calculate_shopping([recipe], {}, {1: Decimal(1)}, budget=Decimal("0.02"))

    items = {item.ingredient_id: item for item in result.items}
    assert items[1].purchased
    assert items[1].estimated_cost == items[2].estimated_cost == Decimal("0.01")
    assert items[1].remaining_cost == Decimal("0.00")
    assert items[3].estimated_cost is None
    assert items[3].remaining_cost is None
    assert result.estimated_total == Decimal("0.02")
    assert result.remaining_total == Decimal("0.01")
    assert result.unpriced_items == 1
    assert not result.over_budget


def test_large_totals_preserve_the_price_of_small_items() -> None:
    bulk = IngredientSpec(
        1, "Крупа", Unit.G, Decimal("9999999999.99"), Decimal("0.001")
    )
    piece = IngredientSpec(2, "Яблоко", Unit.PCS, Decimal("0.01"))
    quantity = Decimal("999999999.999")
    recipe = PlannedRecipe(100, 1, [RecipeLine(bulk, quantity, Unit.KG)])
    extra = PlannedRecipe(1, 1, [RecipeLine(piece, Decimal(1), Unit.PCS)])

    result = calculate_shopping([recipe] * 20 + [extra], {}, {})

    with localcontext() as context:
        context.prec = 50
        expected = quantity * 1000 * 100 * 20 * Decimal(
            "9999999999.99"
        ) * 1000 + Decimal("0.01")
    assert result.estimated_total == result.remaining_total == expected


def test_nutrition_scales_mass_volume_and_pieces_and_keeps_known_nutrients() -> None:
    oats = IngredientSpec(
        1,
        "Овсянка",
        Unit.G,
        kcal=Decimal(380),
        protein=Decimal(13),
        fat=Decimal(7),
        carbs=Decimal(60),
    )
    egg = IngredientSpec(
        2,
        "Яйцо",
        Unit.PCS,
        kcal=Decimal(72),
        protein=Decimal(6),
        fat=Decimal(5),
        carbs=Decimal("0.5"),
    )
    broth = IngredientSpec(3, "Бульон", Unit.ML, kcal=Decimal(10), fat=Decimal("0.2"))
    ingredients = [
        RecipeLine(oats, Decimal(120), Unit.G),
        RecipeLine(egg, Decimal(2), Unit.PCS),
    ]
    with_broth = [*ingredients, RecipeLine(broth, Decimal("0.1"), Unit.L)]

    complete = calculate_nutrition([PlannedRecipe(1, 2, ingredients)])
    partial = calculate_nutrition([PlannedRecipe(1, 2, with_broth)])

    assert complete == Nutrition(
        Decimal(300), Decimal("13.8"), Decimal("9.2"), Decimal("36.5"), True
    )
    assert partial == Nutrition(
        Decimal(305), Decimal("13.8"), Decimal("9.3"), Decimal("36.5"), False
    )
