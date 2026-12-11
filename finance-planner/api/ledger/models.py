from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import models
from django.db.models import ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce, Round

from currencies.models import CURRENCY_CODE_LENGTH, CURRENCY_CODE_PATTERN, ExchangeRate

MONEY_MAX_DIGITS = 14
MONEY_DECIMAL_PLACES = 2
# Сумма в numeric(14,2) меньше 10 в двенадцатой степени: двенадцать цифр до точки
MONEY_LIMIT = Decimal(10) ** (MONEY_MAX_DIGITS - MONEY_DECIMAL_PLACES)
DEFAULT_CURRENCY = "RUB"
ACCOUNT_NAME_MAX_LENGTH = 100
CATEGORY_NAME_MAX_LENGTH = 60
NOTE_MAX_LENGTH = 255
ACCOUNT_KIND_MAX_LENGTH = 16
CATEGORY_KIND_MAX_LENGTH = 8
OPERATION_KIND_MAX_LENGTH = 12
RULE_NAME_MAX_LENGTH = 100
RULE_FREQUENCY_MAX_LENGTH = 8
MONTH_DAY_RANGE = (1, 31)
WEEK_DAY_RANGE = (1, 7)


class AccountKind(models.TextChoices):
    CASH = "cash", "Наличные"
    CARD = "card", "Карта"
    SAVINGS = "savings", "Накопительный"


class CategoryKind(models.TextChoices):
    INCOME = "income", "Доход"
    EXPENSE = "expense", "Расход"


class RuleFrequency(models.TextChoices):
    MONTHLY = "monthly", "Ежемесячно"
    WEEKLY = "weekly", "Еженедельно"


class OperationKind(models.TextChoices):
    INCOME = "income", "Доход"
    EXPENSE = "expense", "Расход"
    TRANSFER_OUT = "transfer_out", "Списание перевода"
    TRANSFER_IN = "transfer_in", "Зачисление перевода"


CATEGORY_OPERATION_KINDS = [OperationKind.INCOME.value, OperationKind.EXPENSE.value]
TRANSFER_OPERATION_KINDS = [OperationKind.TRANSFER_OUT.value, OperationKind.TRANSFER_IN.value]

INCREASING_OPERATION_KINDS = [OperationKind.INCOME.value, OperationKind.TRANSFER_IN.value]
DECREASING_OPERATION_KINDS = [OperationKind.EXPENSE.value, OperationKind.TRANSFER_OUT.value]

# День подходит периодичности. Две ветки заодно ограничивают и список периодичностей
MONTHLY_DAY_CONDITION = Q(frequency=RuleFrequency.MONTHLY, day__range=MONTH_DAY_RANGE)
WEEKLY_DAY_CONDITION = Q(frequency=RuleFrequency.WEEKLY, day__range=WEEK_DAY_RANGE)
RULE_END_AFTER_START_CONDITION = Q(end_date__isnull=True) | Q(end_date__gte=F("start_date"))
RULE_NEXT_AFTER_START_CONDITION = Q(next_date__gte=F("start_date"))

# Доход и расход относятся к категории, операции перевода к переводу. Две ветки заодно ограничивают и список видов
CATEGORY_OPERATION_CONDITION = Q(kind__in=CATEGORY_OPERATION_KINDS, category__isnull=False, transfer__isnull=True)
TRANSFER_OPERATION_CONDITION = Q(kind__in=TRANSFER_OPERATION_KINDS, category__isnull=True, transfer__isnull=False)


def build_money_field() -> models.DecimalField:
    return models.DecimalField(max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)


def build_rub_amount() -> Coalesce:
    # Рублёвый эквивалент считается у каждой операции и округляется до копейки: ROUND в PostgreSQL округляет половину от нуля,
    # как ROUND_HALF_UP в Python, поэтому итоги равны суммам эквивалентов, которые видны в списке операций.
    # У рублёвой операции курса нет, соединение даёт NULL, и берётся сама сумма
    amount = F("amount")
    rate_value = F("exchange_rate__value")
    rate_nominal = F("exchange_rate__nominal")
    exact_rub_amount = ExpressionWrapper(amount * rate_value / rate_nominal, output_field=models.DecimalField())
    rounded_rub_amount = Round(exact_rub_amount, MONEY_DECIMAL_PLACES)

    return Coalesce(rounded_rub_amount, amount, output_field=build_money_field())


def sum_operation_amounts(operation_kinds: list[str]) -> Coalesce:
    kind_filter = Q(operations__kind__in=operation_kinds)
    zero_amount = Value(Decimal("0"), output_field=build_money_field())

    return Coalesce(Sum("operations__amount", filter=kind_filter), zero_amount, output_field=build_money_field())


class AccountQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> AccountQuerySet:
        return self.filter(user=user)

    def with_balance(self) -> AccountQuerySet:
        # Баланс не хранится: начальный остаток плюс доходы и зачисления минус расходы и списания, одним запросом с группировкой
        incoming_total = sum_operation_amounts(INCREASING_OPERATION_KINDS)
        outgoing_total = sum_operation_amounts(DECREASING_OPERATION_KINDS)

        return self.annotate(balance=F("initial_balance") + incoming_total - outgoing_total)


class CategoryQuerySet(models.QuerySet):
    def visible_to(self, user: AbstractBaseUser) -> CategoryQuerySet:
        return self.filter(Q(user=user) | Q(user__isnull=True))


class OperationQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> OperationQuerySet:
        return self.filter(user=user)


class TransferQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> TransferQuerySet:
        return self.filter(user=user)


class RecurringRuleQuerySet(models.QuerySet):
    def for_user(self, user: AbstractBaseUser) -> RecurringRuleQuerySet:
        return self.filter(user=user)


class Account(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="accounts", verbose_name="владелец")
    name = models.CharField("название", max_length=ACCOUNT_NAME_MAX_LENGTH)
    kind = models.CharField("тип", max_length=ACCOUNT_KIND_MAX_LENGTH, choices=AccountKind.choices)
    currency = models.CharField("валюта", max_length=CURRENCY_CODE_LENGTH, default=DEFAULT_CURRENCY)
    initial_balance = models.DecimalField("начальный остаток", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES, default=Decimal("0"))
    is_archived = models.BooleanField("в архиве", default=False)
    created_at = models.DateTimeField("создан", auto_now_add=True)

    objects = AccountQuerySet.as_manager()

    class Meta:
        verbose_name = "счёт"
        verbose_name_plural = "счета"

        constraints = [
            models.CheckConstraint(condition=Q(kind__in=AccountKind.values), name="ledger_account_kind_valid"),
            models.CheckConstraint(condition=Q(currency__regex=CURRENCY_CODE_PATTERN), name="ledger_account_currency_code"),
        ]

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    # У общей категории владельца нет: такие категории заводит миграция данных, и видны они всем пользователям
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="categories",
        verbose_name="владелец",
    )

    name = models.CharField("название", max_length=CATEGORY_NAME_MAX_LENGTH)
    kind = models.CharField("вид", max_length=CATEGORY_KIND_MAX_LENGTH, choices=CategoryKind.choices)

    objects = CategoryQuerySet.as_manager()

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "категории"

        constraints = [
            models.CheckConstraint(condition=Q(kind__in=CategoryKind.values), name="ledger_category_kind_valid"),
            # Без nulls_distinct=False PostgreSQL считал бы пустых владельцев разными и пропускал повторы среди общих категорий
            models.UniqueConstraint(fields=["user", "kind", "name"], nulls_distinct=False, name="ledger_category_unique_name"),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def is_common(self) -> bool:
        return self.user_id is None


class Transfer(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transfers", verbose_name="владелец")
    from_account = models.ForeignKey(Account, on_delete=models.RESTRICT, related_name="outgoing_transfers", verbose_name="счёт списания")
    to_account = models.ForeignKey(Account, on_delete=models.RESTRICT, related_name="incoming_transfers", verbose_name="счёт зачисления")
    amount_out = models.DecimalField("списано", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)
    amount_in = models.DecimalField("зачислено", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)

    # Разница в рублях появляется только у перевода между счетами в разных валютах
    exchange_difference = models.DecimalField(
        "курсовая разница",
        max_digits=MONEY_MAX_DIGITS,
        decimal_places=MONEY_DECIMAL_PLACES,
        default=Decimal("0"),
    )

    date = models.DateField("дата")
    note = models.CharField("заметка", max_length=NOTE_MAX_LENGTH, blank=True, default="")
    created_at = models.DateTimeField("создан", auto_now_add=True)

    objects = TransferQuerySet.as_manager()

    class Meta:
        verbose_name = "перевод"
        verbose_name_plural = "переводы"

        constraints = [
            models.CheckConstraint(condition=~Q(from_account=F("to_account")), name="ledger_transfer_accounts_differ"),
            models.CheckConstraint(condition=Q(amount_out__gt=0) & Q(amount_in__gt=0), name="ledger_transfer_amounts_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.amount_out}"


class RecurringRule(models.Model):
    # Модель лежит в ledger, а не в recurring: операция ссылается на правило, а правило на счёт и категорию,
    # и в разных приложениях эти ссылки дали бы цикл. Вид операций правила не хранится: он равен виду категории
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recurring_rules", verbose_name="владелец")
    name = models.CharField("название", max_length=RULE_NAME_MAX_LENGTH)
    account = models.ForeignKey(Account, on_delete=models.RESTRICT, related_name="recurring_rules", verbose_name="счёт")
    category = models.ForeignKey(Category, on_delete=models.RESTRICT, related_name="recurring_rules", verbose_name="категория")
    amount = models.DecimalField("сумма", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)
    frequency = models.CharField("периодичность", max_length=RULE_FREQUENCY_MAX_LENGTH, choices=RuleFrequency.choices)
    day = models.SmallIntegerField("день")
    start_date = models.DateField("начало")
    end_date = models.DateField("конец", null=True, blank=True)
    is_active = models.BooleanField("включено", default=True)
    # Следующая необработанная плановая дата. Двигается только вперёд, поэтому каждая дата обрабатывается один раз
    next_date = models.DateField("следующая дата")
    created_at = models.DateTimeField("создано", auto_now_add=True)

    objects = RecurringRuleQuerySet.as_manager()

    class Meta:
        verbose_name = "периодическое правило"
        verbose_name_plural = "периодические правила"

        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ledger_recurringrule_amount_positive"),
            models.CheckConstraint(condition=MONTHLY_DAY_CONDITION | WEEKLY_DAY_CONDITION, name="ledger_recurringrule_day_valid"),
            models.CheckConstraint(condition=RULE_END_AFTER_START_CONDITION, name="ledger_recurringrule_end_after_start"),
            models.CheckConstraint(condition=RULE_NEXT_AFTER_START_CONDITION, name="ledger_recurringrule_next_after_start"),
        ]

    def __str__(self) -> str:
        return self.name


class Operation(models.Model):
    # Отдельные индексы по владельцу и счёту не создаются: их покрывают составные индексы с датой в Meta.indexes
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False, related_name="operations", verbose_name="владелец")
    account = models.ForeignKey(Account, on_delete=models.RESTRICT, db_index=False, related_name="operations", verbose_name="счёт")
    category = models.ForeignKey(Category, on_delete=models.RESTRICT, null=True, blank=True, related_name="operations", verbose_name="категория")
    kind = models.CharField("вид", max_length=OPERATION_KIND_MAX_LENGTH, choices=OperationKind.choices)
    amount = models.DecimalField("сумма", max_digits=MONEY_MAX_DIGITS, decimal_places=MONEY_DECIMAL_PLACES)
    date = models.DateField("дата")
    note = models.CharField("заметка", max_length=NOTE_MAX_LENGTH, blank=True, default="")
    transfer = models.ForeignKey(Transfer, on_delete=models.CASCADE, null=True, blank=True, related_name="operations", verbose_name="перевод")

    # Удалённое правило оставляет созданные им операции, а плановая дата остаётся в них как след срабатывания.
    # Отдельный индекс внешнего ключа не нужен: операции правила находит частичный уникальный индекс пары «правило и плановая дата»,
    # а обычный индекс хранил бы запись и для каждой операции без правила
    recurring_rule = models.ForeignKey(
        RecurringRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_index=False,
        related_name="operations",
        verbose_name="правило",
    )

    planned_date = models.DateField("плановая дата", null=True, blank=True)

    # Операция по счёту в валюте ссылается на зафиксированную строку курса, рублёвая курса не имеет. Строки курсов не меняются
    # и не удаляются, поэтому старая операция не пересчитывается. Индекс не нужен: операции по курсу никто не ищет,
    # а обычный индекс хранил бы запись и для каждой рублёвой операции
    exchange_rate = models.ForeignKey(
        ExchangeRate,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        db_index=False,
        related_name="operations",
        verbose_name="курс",
    )

    created_at = models.DateTimeField("создана", auto_now_add=True)

    objects = OperationQuerySet.as_manager()

    class Meta:
        verbose_name = "операция"
        verbose_name_plural = "операции"

        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ledger_operation_amount_positive"),
            models.CheckConstraint(
                condition=CATEGORY_OPERATION_CONDITION | TRANSFER_OPERATION_CONDITION,
                name="ledger_operation_category_or_transfer",
            ),
            models.UniqueConstraint(
                fields=["transfer", "kind"],
                condition=Q(transfer__isnull=False),
                name="ledger_operation_unique_transfer_kind",
            ),
            # Пара «правило и плановая дата» уникальна. Параллельные запуски разводит блокировка строки правила, а ключ страхует
            # от повторного начисления, если next_date вернули назад вручную или из-за ошибки в коде
            models.UniqueConstraint(
                fields=["recurring_rule", "planned_date"],
                condition=Q(recurring_rule__isnull=False),
                name="ledger_operation_unique_rule_date",
            ),
            models.CheckConstraint(
                condition=Q(recurring_rule__isnull=True) | Q(planned_date__isnull=False),
                name="ledger_operation_rule_has_planned_date",
            ),
        ]

        indexes = [
            models.Index(fields=["user", "date"], name="ledger_operation_user_date"),
            models.Index(fields=["account", "date"], name="ledger_operation_account_date"),
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.amount}"

    @property
    def amount_rub(self) -> Decimal:
        # Проверяется идентификатор, а не сам курс: так у рублёвой операции не уходит лишний запрос к таблице курсов
        if self.exchange_rate_id is None:
            return self.amount

        return self.exchange_rate.convert_to_rub(self.amount)
