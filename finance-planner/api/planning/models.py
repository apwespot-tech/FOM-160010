from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import models
from django.db.models import BooleanField, ExpressionWrapper, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from ledger.models import build_money_field, Category, MONEY_DECIMAL_PLACES, MONEY_MAX_DIGITS, Operation, OperationKind
from planning.months import next_month_start


class BudgetQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> BudgetQuerySet:
        return self.filter(user=user)

    def for_month(self, month_start: date) -> BudgetQuerySet:
        # Потрачено не хранится: это расходы категории за месяц бюджета по всем счетам владельца. Границы месяца
        # подставляются в подзапрос значениями, поэтому он идёт по индексу «пользователь и дата»
        month_end = next_month_start(month_start)

        monthly_expenses = (
            Operation.objects
            .filter(user=OuterRef("user"), category=OuterRef("category"), kind=OperationKind.EXPENSE, date__gte=month_start, date__lt=month_end)
            .values("category")
            .annotate(total=Sum("amount"))
            .values("total")
        )

        zero_amount = Value(Decimal("0"), output_field=build_money_field())
        spent_amount = Coalesce(Subquery(monthly_expenses, output_field=build_money_field()), zero_amount)
        is_exceeded = ExpressionWrapper(Q(spent_amount__gt=F("limit_amount")), output_field=BooleanField())

        return (
            self
            .filter(month=month_start)
            .annotate(spent_amount=spent_amount)
            .annotate(remaining_amount=F("limit_amount") - F("spent_amount"), is_exceeded=is_exceeded)
        )


class Budget(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets", verbose_name="владелец")
    # Бюджет удаляется вместе со своей категорией: удалить можно только категорию без операций и правил
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="budgets", verbose_name="категория")
    month = models.DateField("месяц")
    limit_amount = models.DecimalField("лимит", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)

    objects = BudgetQuerySet.as_manager()

    class Meta:
        verbose_name = "бюджет"
        verbose_name_plural = "бюджеты"

        constraints = [
            models.UniqueConstraint(fields=["user", "month", "category"], name="planning_budget_unique_month_category"),
            models.CheckConstraint(condition=Q(month__day=1), name="planning_budget_month_first_day"),
            models.CheckConstraint(condition=Q(limit_amount__gt=0), name="planning_budget_limit_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.month:%Y-%m} {self.limit_amount}"

