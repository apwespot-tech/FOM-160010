from dataclasses import dataclass
from decimal import Decimal

from mealbasket_core import Unit
from sqlalchemy.orm import Session

from .models import Ingredient, Recipe, RecipeIngredient
from .schemas import Diet, Meal


@dataclass(frozen=True, slots=True)
class StarterIngredient:
    name: str
    unit: Unit
    price: int
    price_quantity: int
    nutrition: tuple[str, str, str, str]


_INGREDIENTS = (
    StarterIngredient("Овсяные хлопья", Unit.G, 115, 500, ("366", "12", "6", "62")),
    StarterIngredient(
        "Замороженные ягоды", Unit.G, 289, 300, ("49", "0.9", "0.5", "10")
    ),
    StarterIngredient("Молоко", Unit.ML, 108, 1000, ("52", "3", "2.5", "4.7")),
    StarterIngredient("Бананы", Unit.PCS, 29, 1, ("105", "1.3", "0.4", "27")),
    StarterIngredient("Греческий йогурт", Unit.G, 89, 150, ("73", "9", "2", "4.2")),
    StarterIngredient("Яйца", Unit.PCS, 134, 10, ("72", "6.3", "4.8", "0.4")),
    StarterIngredient("Шпинат", Unit.G, 146, 125, ("23", "2.9", "0.4", "3.6")),
    StarterIngredient("Помидоры", Unit.G, 249, 1000, ("18", "0.9", "0.2", "3.9")),
    StarterIngredient(
        "Нут консервированный", Unit.G, 119, 240, ("139", "7", "2.8", "21")
    ),
    StarterIngredient("Огурцы", Unit.G, 218, 1000, ("15", "0.7", "0.1", "3.6")),
    StarterIngredient("Лимон", Unit.PCS, 37, 1, ("24", "0.9", "0.2", "8")),
    StarterIngredient("Оливковое масло", Unit.ML, 669, 500, ("810", "0", "91", "0")),
    StarterIngredient("Гречка", Unit.G, 112, 800, ("343", "13", "3.4", "72")),
    StarterIngredient("Шампиньоны", Unit.G, 169, 400, ("22", "3.1", "0.3", "3.3")),
    StarterIngredient("Репчатый лук", Unit.G, 59, 1000, ("40", "1.1", "0.1", "9.3")),
    StarterIngredient("Морковь", Unit.G, 68, 1000, ("41", "0.9", "0.2", "9.6")),
    StarterIngredient("Куриное филе", Unit.G, 448, 1000, ("120", "22", "2.6", "0")),
    StarterIngredient("Рис", Unit.G, 132, 900, ("365", "7.1", "0.7", "80")),
    StarterIngredient("Филе лосося", Unit.G, 799, 400, ("208", "20", "13", "0")),
    StarterIngredient("Булгур", Unit.G, 129, 450, ("342", "12", "1.3", "76")),
    StarterIngredient("Брокколи", Unit.G, 159, 400, ("34", "2.8", "0.4", "6.6")),
    StarterIngredient("Макароны", Unit.G, 119, 450, ("352", "12", "1.5", "73")),
    StarterIngredient("Сливки", Unit.ML, 129, 200, ("120", "3", "10", "4.5")),
    StarterIngredient("Красная чечевица", Unit.G, 166, 450, ("352", "25", "1", "60")),
)


@dataclass(frozen=True, slots=True)
class StarterRecipe:
    title: str
    description: str
    meal: Meal
    diet: Diet
    minutes: int
    cover: str | None
    ingredients: tuple[tuple[str, str, Unit], ...]
    instructions: tuple[str, ...]


_RECIPES = (
    StarterRecipe(
        title="Овсянка с ягодами",
        description="Сливочная каша с ягодами и ломтиками банана.",
        meal=Meal.BREAKFAST,
        diet=Diet.VEGETARIAN,
        minutes=15,
        cover=None,
        ingredients=(
            ("Овсяные хлопья", "100", Unit.G),
            ("Молоко", "0.4", Unit.L),
            ("Замороженные ягоды", "120", Unit.G),
            ("Бананы", "1", Unit.PCS),
        ),
        instructions=(
            "Доведите молоко до слабого кипения и всыпьте овсяные хлопья.",
            "Варите около 7 минут, помешивая. Добавьте ягоды и прогрейте ещё 2 минуты.",
            "Разложите кашу по тарелкам и добавьте нарезанный банан.",
        ),
    ),
    StarterRecipe(
        title="Йогурт с бананом и ягодами",
        description="Быстрый завтрак с густым йогуртом и фруктами.",
        meal=Meal.BREAKFAST,
        diet=Diet.VEGETARIAN,
        minutes=10,
        cover=None,
        ingredients=(
            ("Греческий йогурт", "300", Unit.G),
            ("Бананы", "2", Unit.PCS),
            ("Замороженные ягоды", "80", Unit.G),
            ("Овсяные хлопья", "30", Unit.G),
        ),
        instructions=(
            "Прогрейте ягоды в сотейнике до мягкости, затем дайте им немного остыть.",
            "Разложите йогурт по мискам, добавьте ломтики банана, ягоды и хлопья.",
        ),
    ),
    StarterRecipe(
        title="Омлет со шпинатом",
        description="Нежный омлет с томатами и свежими листьями шпината.",
        meal=Meal.BREAKFAST,
        diet=Diet.VEGETARIAN,
        minutes=15,
        cover=None,
        ingredients=(
            ("Яйца", "4", Unit.PCS),
            ("Шпинат", "60", Unit.G),
            ("Помидоры", "100", Unit.G),
            ("Оливковое масло", "10", Unit.ML),
        ),
        instructions=(
            "Нарежьте томаты, промойте шпинат и взбейте яйца вилкой.",
            "Прогрейте томаты со шпинатом на масле и залейте яйцами.",
            "Готовьте под крышкой на умеренном огне, пока яйца полностью не схватятся.",
        ),
    ),
    StarterRecipe(
        title="Салат с нутом",
        description="Нут, огурец и помидоры с лимонной заправкой.",
        meal=Meal.LUNCH,
        diet=Diet.VEGAN,
        minutes=20,
        cover=None,
        ingredients=(
            ("Нут консервированный", "240", Unit.G),
            ("Огурцы", "150", Unit.G),
            ("Помидоры", "0.2", Unit.KG),
            ("Лимон", "0.5", Unit.PCS),
            ("Оливковое масло", "20", Unit.ML),
        ),
        instructions=(
            "Слейте жидкость из банки и промойте нут. Нарежьте огурцы и помидоры.",
            "Смешайте сок половины лимона с оливковым маслом.",
            "Соедините нут с овощами и полейте заправкой.",
        ),
    ),
    StarterRecipe(
        title="Гречка с шампиньонами",
        description="Рассыпчатая гречка с поджаренными грибами и луком.",
        meal=Meal.LUNCH,
        diet=Diet.VEGAN,
        minutes=35,
        cover=None,
        ingredients=(
            ("Гречка", "140", Unit.G),
            ("Шампиньоны", "200", Unit.G),
            ("Репчатый лук", "80", Unit.G),
            ("Морковь", "80", Unit.G),
            ("Оливковое масло", "15", Unit.ML),
        ),
        instructions=(
            "Промойте гречку и сварите её до готовности.",
            "Нарежьте лук, морковь и шампиньоны. Обжарьте их на оливковом масле.",
            "Смешайте гречку с овощами и грибами, прогрейте на сковороде 2 минуты.",
        ),
    ),
    StarterRecipe(
        title="Куриный суп с рисом",
        description="Лёгкий суп с куриным филе, морковью и рисом.",
        meal=Meal.LUNCH,
        diet=Diet.ANY,
        minutes=45,
        cover=None,
        ingredients=(
            ("Куриное филе", "250", Unit.G),
            ("Рис", "70", Unit.G),
            ("Морковь", "100", Unit.G),
            ("Репчатый лук", "70", Unit.G),
        ),
        instructions=(
            "Залейте филе водой до желаемой густоты, доведите до кипения и снимите пену.",
            "Добавьте нарезанные овощи и промытый рис, варите до мягкости риса.",
            "Достаньте готовое филе, нарежьте и верните в суп.",
        ),
    ),
    StarterRecipe(
        title="Лосось с овощами и булгуром",
        description="Запечённое филе лосося с булгуром, брокколи и лимоном.",
        meal=Meal.DINNER,
        diet=Diet.ANY,
        minutes=35,
        cover=None,
        ingredients=(
            ("Филе лосося", "320", Unit.G),
            ("Булгур", "120", Unit.G),
            ("Брокколи", "240", Unit.G),
            ("Лимон", "0.5", Unit.PCS),
            ("Оливковое масло", "15", Unit.ML),
        ),
        instructions=(
            "Поставьте булгур вариться по инструкции на упаковке.",
            "Выложите лосося и брокколи в форму, полейте маслом и лимонным соком.",
            "Запекайте при 200 °C до готовности лосося и подавайте с булгуром.",
        ),
    ),
    StarterRecipe(
        title="Паста с шампиньонами",
        description="Паста с грибами в сливочном соусе.",
        meal=Meal.DINNER,
        diet=Diet.VEGETARIAN,
        minutes=25,
        cover=None,
        ingredients=(
            ("Макароны", "180", Unit.G),
            ("Шампиньоны", "250", Unit.G),
            ("Репчатый лук", "70", Unit.G),
            ("Сливки", "150", Unit.ML),
            ("Оливковое масло", "12", Unit.ML),
        ),
        instructions=(
            "Сварите пасту по инструкции на упаковке.",
            "Обжарьте нарезанные шампиньоны и лук на оливковом масле.",
            "Влейте сливки, прогрейте соус несколько минут и смешайте с пастой.",
        ),
    ),
    StarterRecipe(
        title="Тушёная чечевица с овощами",
        description="Густое овощное рагу с красной чечевицей.",
        meal=Meal.DINNER,
        diet=Diet.VEGAN,
        minutes=30,
        cover=None,
        ingredients=(
            ("Красная чечевица", "160", Unit.G),
            ("Морковь", "100", Unit.G),
            ("Репчатый лук", "80", Unit.G),
            ("Помидоры", "220", Unit.G),
            ("Оливковое масло", "15", Unit.ML),
        ),
        instructions=(
            "Нарежьте овощи, промойте чечевицу.",
            "Обжарьте лук и морковь на масле, добавьте помидоры и чечевицу.",
            "Влейте воду до желаемой густоты и тушите около 20 минут, пока чечевица не станет мягкой.",
        ),
    ),
)


def seed_catalog(db: Session, owner_id: int) -> None:
    ingredients: dict[str, Ingredient] = {}
    for starter in _INGREDIENTS:
        kcal, protein, fat, carbs = map(Decimal, starter.nutrition)
        ingredient = Ingredient(
            owner_id=owner_id,
            name=starter.name,
            name_key=starter.name.casefold(),
            unit=starter.unit,
            price=Decimal(starter.price),
            price_quantity=Decimal(starter.price_quantity),
            kcal=kcal,
            protein=protein,
            fat=fat,
            carbs=carbs,
        )
        ingredients[starter.name] = ingredient
    db.add_all(ingredients.values())
    db.flush()

    db.add_all(
        Recipe(
            owner_id=owner_id,
            title=starter.title,
            description=starter.description,
            meal=starter.meal,
            diet=starter.diet,
            minutes=starter.minutes,
            servings=2,
            cover=starter.cover,
            instructions=list(starter.instructions),
            ingredients=[
                RecipeIngredient(
                    owner_id=owner_id,
                    ingredient_id=ingredients[name].id,
                    quantity=Decimal(quantity),
                    unit=unit,
                    position=position,
                )
                for position, (name, quantity, unit) in enumerate(
                    starter.ingredients, start=1
                )
            ],
        )
        for starter in _RECIPES
    )
