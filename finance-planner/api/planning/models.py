from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import models
from django.db.models import BooleanField, ExpressionWrapper, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from ledger.models import (
    Account,
    build_money_field,
    build_rub_amount,
    Category,
    MONEY_DECIMAL_PLACES,
    MONEY_MAX_DIGITS,
    Operation,
    OperationKind,
)
from planning.months import next_month_start

GOAL_NAME_MAX_LENGTH = 100


class BudgetQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> BudgetQuerySet:
        return self.filter(user=user)

    def for_month(self, month_start: date) -> BudgetQuerySet:
        # Потрачено не хранится: это расходы категории за месяц бюджета по всем счетам владельца в рублях, у операции в валюте
        # по её зафиксированному курсу. Границы месяца подставляются в подзапрос значениями, поэтому он идёт по индексу
        # «пользователь и дата»
        month_end = next_month_start(month_start)
        expense_sum = Sum(build_rub_amount())

        monthly_expenses = (
            Operation.objects
            .filter(user=OuterRef("user"), category=OuterRef("category"), kind=OperationKind.EXPENSE, date__gte=month_start, date__lt=month_end)
            .values("category")
            .annotate(total=expense_sum)
            .values("total")
        )

        zero_amount = Value(Decimal("0"), output_field=build_money_field())
        spent_subquery = Subquery(monthly_expenses, output_field=build_money_field())
        spent_amount = Coalesce(spent_subquery, zero_amount)
        exceeded_condition = Q(spent_amount__gt=F("limit_amount"))
        is_exceeded = ExpressionWrapper(exceeded_condition, output_field=BooleanField())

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


class GoalQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> GoalQuerySet:
        return self.filter(user=user)

    def with_current_amount(self) -> GoalQuerySet:
        # Накопленное по цели со счётом равно балансу этого счёта и считается тем же агрегатом, что на странице счетов.
        # У цели без счёта подзапрос пуст, и берётся сумма, которую пользователь ведёт вручную
        account_balance = Account.objects.filter(id=OuterRef("account_id")).with_balance().values("balance")
        balance_subquery = Subquery(account_balance, output_field=build_money_field())
        current_amount = Coalesce(balance_subquery, F("saved_amount"))

        return self.annotate(current_amount=current_amount)


class Goal(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="goals", verbose_name="владелец")
    name = models.CharField("название", max_length=GOAL_NAME_MAX_LENGTH)
    target_amount = models.DecimalField("целевая сумма", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)
    deadline = models.DateField("срок")

    # Баланс счёта нельзя поделить между целями, поэтому к счёту привязана не больше чем одна цель
    account = models.OneToOneField(Account, on_delete=models.RESTRICT, null=True, blank=True, related_name="goal", verbose_name="счёт")

    saved_amount = models.DecimalField("накоплено вручную", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES, default=Decimal("0"))
    created_at = models.DateTimeField("создана", auto_now_add=True)

    objects = GoalQuerySet.as_manager()

    class Meta:
        verbose_name = "цель"
        verbose_name_plural = "цели"

        constraints = [
            models.CheckConstraint(condition=Q(target_amount__gt=0), name="planning_goal_target_positive"),
            models.CheckConstraint(condition=Q(saved_amount__gte=0), name="planning_goal_saved_not_negative"),
        ]

    def __str__(self) -> str:
        return self.name
