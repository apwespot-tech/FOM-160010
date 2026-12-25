from decimal import Decimal, localcontext

import pytest
from mealbasket_core import (
    IncompatibleUnitError,
    IngredientSpec,
    Nutrition,
    PlannedRecipe,
    PurchaseSummary,
    RecipeLine,
    Unit,
    calculate_nutrition,
    calculate_shopping,
    convert_quantity,
    cooking_quantities,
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
    assert item.package_count == item.remaining_package_count == 1
    assert item.package_quantity == Decimal(1000)
    assert item.package_cost == result.package_total == Decimal("140.00")
    assert item.remaining_cost == result.remaining_total == Decimal("140.00")
    assert result.purchased_total == Decimal("140.00")
    assert result.unpriced_items == 0
    assert result.over_budget


def test_fractional_servings_do_not_round_each_meal_up() -> None:
    apple = IngredientSpec(1, "Яблоко", Unit.PCS, Decimal(25))
    recipe = PlannedRecipe(1, 3, [RecipeLine(apple, Decimal(2), Unit.PCS)])

    (item,) = calculate_shopping([recipe, recipe, recipe], {}, {}).items

    assert item.required == item.to_buy == Decimal(2)
    assert item.estimated_cost == Decimal("50.00")


def test_cooking_distributes_rounding_over_repeated_portions() -> None:
    rice = IngredientSpec(1, "Рис", Unit.G)
    portion = PlannedRecipe(1, 3, [RecipeLine(rice, Decimal("0.1"), Unit.KG)])
    consumed = {1: Decimal(0)}
    for index, expected in enumerate(("33.334", "33.333", "33.333")):
        charge = cooking_quantities(portion, [portion] * index, consumed)
        assert charge[1] == Decimal(expected)
        consumed[1] += charge[1]
    assert consumed[1] == 100


def test_spending_and_remaining_are_independent_of_current_packaging() -> None:
    rice = IngredientSpec(1, "Рис", Unit.G, Decimal(7), Decimal(300))
    history = PurchaseSummary(rice, Decimal(500), Decimal(400), 1, Decimal(10))
    recipe = PlannedRecipe(1, 1, [RecipeLine(rice, Decimal(700), Unit.G)])
    result = calculate_shopping([recipe], {}, {1: history}, budget=Decimal(16))
    assert result.purchased_total == 10
    assert result.remaining_total == 7
    assert result.weekly_total == 17 and result.over_budget
    assert result.items[0].remaining == 300
    without_recipe = calculate_shopping([], {}, {1: history}, budget=Decimal(9))
    assert without_recipe.weekly_total == 10 and without_recipe.over_budget
    assert not without_recipe.items[0].sources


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
    assert result.unpriced_items == 1
    assert result.package_total == Decimal("15.00")
    assert result.purchased_total == Decimal("5.00")
    assert result.remaining_total == Decimal("10.00")
    assert result.over_budget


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


def test_pack_pricing_and_sources_show_recipe_quantity_and_package_remainder() -> None:
    berries = IngredientSpec(
        4, "Замороженные ягоды", Unit.G, Decimal(289), Decimal(300)
    )
    recipes = [
        PlannedRecipe(
            2,
            2,
            [RecipeLine(berries, Decimal(120), Unit.G)],
            title="Йогурт с бананом и ягодами",
        )
    ]

    result = calculate_shopping(recipes, {}, {})

    (item,) = result.items
    assert item.required == item.to_buy == Decimal(120)
    assert item.estimated_cost == result.estimated_total == Decimal("115.60")
    assert item.package_count == 1
    assert item.package_quantity == Decimal(300)
    assert item.package_cost == result.package_total == Decimal(289)
    assert item.package_quantity - item.to_buy == Decimal(180)
    assert item.sources[0].recipe_title == "Йогурт с бананом и ягодами"
    assert item.sources[0].servings == 2
    assert item.sources[0].quantity == Decimal(120)


def test_same_ingredient_from_multiple_recipes_has_combined_sources() -> None:
    oats = IngredientSpec(1, "Овсяные хлопья", Unit.G, Decimal(115), Decimal(500))
    recipes = [
        PlannedRecipe(2, 2, [RecipeLine(oats, Decimal(30), Unit.G)], title="Йогурт"),
        PlannedRecipe(4, 2, [RecipeLine(oats, Decimal(100), Unit.G)], title="Каша"),
    ]

    (item,) = calculate_shopping(recipes, {}, {}).items

    assert item.required == Decimal(230)
    assert [
        (source.recipe_title, source.servings, source.quantity)
        for source in item.sources
    ] == [
        ("Йогурт", 2, Decimal(30)),
        ("Каша", 4, Decimal(200)),
    ]
    assert item.package_count == 1
    assert item.package_quantity == Decimal(500)


def test_yogurt_menu_example_compares_proportional_and_pack_costs() -> None:
    yogurt = IngredientSpec(1, "Греческий йогурт", Unit.G, Decimal(89), Decimal(150))
    bananas = IngredientSpec(2, "Бананы", Unit.PCS, Decimal(29), Decimal(1))
    berries = IngredientSpec(
        3, "Замороженные ягоды", Unit.G, Decimal(289), Decimal(300)
    )
    oats = IngredientSpec(4, "Овсяные хлопья", Unit.G, Decimal(115), Decimal(500))
    recipe = PlannedRecipe(
        3,
        2,
        [
            RecipeLine(yogurt, Decimal(300), Unit.G),
            RecipeLine(bananas, Decimal(2), Unit.PCS),
            RecipeLine(berries, Decimal(80), Unit.G),
            RecipeLine(oats, Decimal(30), Unit.G),
        ],
        title="Йогурт с бананом и ягодами",
    )

    result = calculate_shopping([recipe], {}, {})

    assert result.estimated_total == Decimal("479.95")
    assert result.package_total == Decimal("758.00")
    assert result.package_total >= result.estimated_total
    by_name = {item.name: item for item in result.items}
    assert by_name["Овсяные хлопья"].required == Decimal(45)
    assert by_name["Овсяные хлопья"].sources[0].servings == 3
