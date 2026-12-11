from django.db import migrations

DEFAULT_CATEGORIES = [
    "Одежда",
    "Обувь",
    "Книги",
    "Техника",
    "Мебель",
    "Для дома",
    "Детские товары",
    "Игрушки",
    "Спорт и отдых",
    "Музыкальные инструменты",
    "Картины",
    "Другое",
]


def add_default_categories(apps, schema_editor):
    """Создаёт стартовый набор категорий; уже существующие не дублируются."""
    Category = apps.get_model("market", "Category")
    for name in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(add_default_categories, migrations.RunPython.noop),
    ]
