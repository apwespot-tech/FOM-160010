from django.conf import settings
from django.db import models


class Category(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Item(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Доступна"
        IN_EXCHANGE = "in_exchange", "В обмене"
        EXCHANGED = "exchanged", "Обменяна"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Владелец",
    )
    title = models.CharField("Название", max_length=200)
    description = models.TextField("Описание", blank=True)
    photo = models.ImageField("Фото", upload_to="items/", blank=True, null=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="items",
        verbose_name="Категория",
    )
    status = models.CharField(
        "Статус", max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        verbose_name = "Вещь"
        verbose_name_plural = "Вещи"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Offer(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает ответа"
        ACCEPTED = "accepted", "Принято"
        REJECTED = "rejected", "Отклонено"

    from_item = models.ForeignKey(
        Item,
        on_delete=models.CASCADE,
        related_name="offers_sent",
        verbose_name="Вещь, которую предлагают",
    )
    to_item = models.ForeignKey(
        Item,
        on_delete=models.CASCADE,
        related_name="offers_received",
        verbose_name="Вещь, на которую хотят обменять",
    )
    status = models.CharField(
        "Статус", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    resolved_at = models.DateTimeField("Дата ответа", null=True, blank=True)

    class Meta:
        verbose_name = "Предложение обмена"
        verbose_name_plural = "Предложения обмена"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(from_item=models.F("to_item")),
                name="offer_items_differ",
            ),
            models.UniqueConstraint(
                fields=["from_item", "to_item"],
                condition=models.Q(status="pending"),
                name="offer_unique_pending_pair",
            ),
        ]

    def __str__(self):
        return f"{self.from_item} → {self.to_item} ({self.get_status_display()})"
