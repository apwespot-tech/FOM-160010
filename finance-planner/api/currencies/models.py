from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db import models
from django.db.models import Q

CURRENCY_CODE_LENGTH = 3
CURRENCY_CODE_PATTERN = r"^[A-Z]{3}$"
# Курс хранится так, как его публикует Банк России: рублей за номинал с четырьмя знаками в дробной части
RATE_MAX_DIGITS = 12
RATE_DECIMAL_PLACES = 4
CENT = Decimal("0.01")


class ExchangeRateQuerySet(models.QuerySet):
    def latest_by_currency(self, on_date: date | None = None) -> ExchangeRateQuerySet:
        # По одному курсу на валюту: последний с датой не позже заданной. DISTINCT ON оставляет у каждой валюты первую строку
        # после сортировки по дате от поздней к ранней
        rates = self

        if on_date is not None:
            rates = rates.filter(date__lte=on_date)

        return rates.order_by("currency", "-date").distinct("currency")

    def find_rate(self, currency: str, on_date: date) -> ExchangeRate | None:
        # Курс, установленный в субботу, действует до понедельника, поэтому берётся последний курс с датой не позже нужной
        return self.filter(currency=currency, date__lte=on_date).order_by("-date").first()


class ExchangeRate(models.Model):
    currency = models.CharField("валюта", max_length=CURRENCY_CODE_LENGTH)
    date = models.DateField("дата")
    nominal = models.IntegerField("номинал")
    value = models.DecimalField("курс", max_digits=RATE_MAX_DIGITS, decimal_places=RATE_DECIMAL_PLACES)

    objects = ExchangeRateQuerySet.as_manager()

    class Meta:
        verbose_name = "курс валюты"
        verbose_name_plural = "курсы валют"

        constraints = [
            models.UniqueConstraint(fields=["currency", "date"], name="currencies_exchangerate_unique_currency_date"),
            models.CheckConstraint(condition=Q(currency__regex=CURRENCY_CODE_PATTERN), name="currencies_exchangerate_currency_code"),
            models.CheckConstraint(condition=Q(nominal__gt=0) & Q(value__gt=0), name="currencies_exchangerate_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.currency} {self.date} {self.nominal}:{self.value}"

    def convert_to_rub(self, amount: Decimal) -> Decimal:
        # Рублёвый эквивалент округляется до копейки от нуля при половине, как ROUND в PostgreSQL: итоги сходятся до копейки
        rub_amount = amount * self.value / self.nominal

        return rub_amount.quantize(CENT, rounding=ROUND_HALF_UP)


class DailyRatesCheck(models.Model):
    # Отметка о закрытом дне: курсы на него пришли или он в Москве наступил без своих курсов. Ежедневная загрузка начинает
    # со дня после последней отметки, а команда истории и демонстрационные данные отметок не ставят
    date = models.DateField("дата", unique=True)

    class Meta:
        verbose_name = "проверенный день курсов"
        verbose_name_plural = "проверенные дни курсов"

    def __str__(self) -> str:
        return self.date.isoformat()
