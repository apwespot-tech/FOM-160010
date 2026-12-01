from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import logging

from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from ledger.models import Category, Operation, RecurringRule, RuleFrequency, WEEK_DAY_RANGE
from ledger.services import (
    ACCOUNT_CURRENCY_MISMATCH_MESSAGE,
    CATEGORY_NOT_FOUND_MESSAGE,
    check_selected_account,
    FieldErrors,
    find_own_account,
    find_visible_category,
)
from recurring.schedule import find_first_plan_date, find_next_plan_date
from users.models import User

logger = logging.getLogger(__name__)

UNIQUE_RULE_DATE_CONSTRAINT = "ledger_operation_unique_rule_date"
# Самый восточный часовой пояс опережает UTC на 14 часов: позже этой даты «сегодня» нет ни у одного пользователя
LATEST_UTC_OFFSET = timedelta(hours=14)
# Изменение этих полей у включённого правила сначала применяет наступившие даты по прежним значениям
FIELDS_APPLIED_BEFORE_CHANGE = ("name", "account_id", "category_id", "amount", "end_date")

WEEK_DAY_MESSAGE = "День недели от 1 до 7, где 1 значит понедельник"
END_BEFORE_START_MESSAGE = "Конец срока не может быть раньше начала"
RULE_CATEGORY_KIND_MESSAGE = "Категорию правила можно сменить только на категорию того же вида"


class RecurringRuleError(Exception):
    def __init__(self, field_errors: FieldErrors) -> None:
        super().__init__(field_errors)
        self.field_errors = field_errors


class RuleAccountArchivedError(Exception):
    pass


class RuleNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class RuleRunResult:
    rule_count: int
    operation_count: int
    failed_count: int


def raise_if_errors(field_errors: FieldErrors) -> None:
    if field_errors:
        raise RecurringRuleError(field_errors)


def is_rule_finished(rule: RecurringRule) -> bool:
    return rule.end_date is not None and rule.next_date > rule.end_date


def is_rule_due(rule: RecurringRule, today: date) -> bool:
    return rule.is_active and rule.next_date <= today and not is_rule_finished(rule)


def describe_rule(rule: RecurringRule) -> dict[str, object]:
    # Следующей даты нет у выключенного правила и у правила, срок которого вышел
    is_waiting = rule.is_active and not is_rule_finished(rule)
    next_date = rule.next_date if is_waiting else None

    return {
        "id": rule.id,
        "name": rule.name,
        "account_id": rule.account_id,
        "category_id": rule.category_id,
        "kind": rule.category.kind,
        "amount": rule.amount,
        "frequency": rule.frequency,
        "day": rule.day,
        "start_date": rule.start_date,
        "end_date": rule.end_date,
        "is_active": rule.is_active,
        "next_date": next_date,
        "created_at": rule.created_at,
    }


def is_duplicate_plan_date(error: IntegrityError) -> bool:
    diagnostics = getattr(error.__cause__, "diag", None)

    return getattr(diagnostics, "constraint_name", None) == UNIQUE_RULE_DATE_CONSTRAINT


def create_rule_operation(rule: RecurringRule, planned_date: date) -> bool:
    # Операция пишется в точке сохранения: нарушение уникальности откатывает только её, а не всю транзакцию правила
    try:
        with transaction.atomic():
            Operation.objects.create(
                user_id=rule.user_id,
                account_id=rule.account_id,
                category_id=rule.category_id,
                kind=rule.category.kind,
                amount=rule.amount,
                date=planned_date,
                note=rule.name,
                recurring_rule=rule,
                planned_date=planned_date,
            )
    except IntegrityError as error:
        # Эту дату уже начислил параллельный запуск, второй раз она не начисляется
        if is_duplicate_plan_date(error):
            return False

        raise

    return True


def apply_due_dates(rule: RecurringRule, today: date) -> int:
    # Пока дата наступила, создаётся операция, а next_date уходит на следующую плановую дату: так догоняется простой сервера.
    # Сохраняет правило вызывающий, в той же транзакции
    created_count = 0

    while is_rule_due(rule, today):
        if create_rule_operation(rule, rule.next_date):
            created_count += 1

        rule.next_date = find_next_plan_date(rule.frequency, rule.day, rule.next_date)

    return created_count


def lock_rule(rule_id: int) -> RecurringRule | None:
    # Блокируется только строка правила: счёт, категория и владелец читаются тем же запросом без блокировки
    rules = RecurringRule.objects.select_for_update(of=("self",)).select_related("user", "account", "category")

    return rules.filter(id=rule_id).first()


def apply_rule(rule_id: int) -> int:
    # Каждое правило применяется в своей транзакции под блокировкой строки: параллельный запуск ждёт, а не начисляет те же даты
    with transaction.atomic():
        rule = lock_rule(rule_id)

        if rule is None:
            return 0

        created_count = apply_due_dates(rule, rule.user.get_today())
        rule.save(update_fields=["next_date"])

    return created_count


def list_due_rule_ids() -> list[int]:
    latest_today = (timezone.now() + LATEST_UTC_OFFSET).date()
    is_within_term = Q(end_date__isnull=True) | Q(end_date__gte=F("next_date"))
    due_rules = RecurringRule.objects.filter(is_within_term, is_active=True, next_date__lte=latest_today).order_by("id")

    return list(due_rules.values_list("id", flat=True))


def apply_due_rules() -> RuleRunResult:
    rule_ids = list_due_rule_ids()
    operation_count = 0
    failed_count = 0

    for rule_id in rule_ids:
        # Ошибка одного правила пишется в журнал и не мешает остальным. Его next_date откатывается вместе с транзакцией,
        # и правило применится при следующем запуске
        try:
            operation_count += apply_rule(rule_id)
        except Exception:
            logger.exception("Правило %s не применилось и будет применено при следующем запуске", rule_id)
            failed_count += 1

    return RuleRunResult(rule_count=len(rule_ids), operation_count=operation_count, failed_count=failed_count)


def check_rule_category(category: Category | None) -> FieldErrors:
    if category is None:
        return [("category_id", CATEGORY_NOT_FOUND_MESSAGE)]

    return []


def check_rule_day(frequency: str, day: int) -> FieldErrors:
    # День месяца от 1 до 31 проверяет схема запроса, а для недели верхняя граница своя
    is_week_day_valid = WEEK_DAY_RANGE[0] <= day <= WEEK_DAY_RANGE[1]

    if frequency == RuleFrequency.WEEKLY and not is_week_day_valid:
        return [("day", WEEK_DAY_MESSAGE)]

    return []


def check_end_date(start_date: date, end_date: date | None) -> FieldErrors:
    if end_date is not None and end_date < start_date:
        return [("end_date", END_BEFORE_START_MESSAGE)]

    return []


def create_rule(
    user: User,
    name: str,
    account_id: int,
    category_id: int,
    amount: Decimal,
    frequency: str,
    day: int,
    start_date: date,
    end_date: date | None,
) -> RecurringRule:
    account = find_own_account(user, account_id)
    category = find_visible_category(user, category_id)
    field_errors = check_selected_account(account) + check_rule_category(category) + check_rule_day(frequency, day)
    field_errors.extend(check_end_date(start_date, end_date))
    raise_if_errors(field_errors)

    # Задним числом правило не начисляет: первая плановая дата не раньше начала и не раньше сегодняшнего дня владельца
    today = user.get_today()
    next_date = find_first_plan_date(frequency, day, max(start_date, today))

    try:
        with transaction.atomic():
            rule = RecurringRule.objects.create(
                user_id=account.user_id,
                name=name,
                account=account,
                category=category,
                amount=amount,
                frequency=frequency,
                day=day,
                start_date=start_date,
                end_date=end_date,
                next_date=next_date,
            )

            apply_due_dates(rule, today)
            rule.save(update_fields=["next_date"])
    except IntegrityError as error:
        # Внешний ключ проверяется при фиксации транзакции: счёт или категорию могли удалить между проверкой и записью
        account_errors = check_selected_account(find_own_account(user, account_id))
        category_errors = check_rule_category(find_visible_category(user, category_id))

        if account_errors or category_errors:
            raise RecurringRuleError(account_errors + category_errors) from error

        raise

    return rule


def check_rule_account_change(user: User, rule: RecurringRule, new_account_id: int) -> FieldErrors:
    new_account = find_own_account(user, new_account_id)
    account_errors = check_selected_account(new_account)

    if account_errors:
        return account_errors

    if new_account.currency != rule.account.currency:
        return [("account_id", ACCOUNT_CURRENCY_MISMATCH_MESSAGE)]

    return []


def check_rule_category_change(user: User, rule: RecurringRule, new_category_id: int) -> FieldErrors:
    new_category = find_visible_category(user, new_category_id)

    if new_category is None:
        return [("category_id", CATEGORY_NOT_FOUND_MESSAGE)]

    if new_category.kind != rule.category.kind:
        return [("category_id", RULE_CATEGORY_KIND_MESSAGE)]

    return []


def check_rule_changes(user: User, rule: RecurringRule, changes: dict[str, object]) -> FieldErrors:
    field_errors = []
    new_account_id = changes.get("account_id", rule.account_id)
    new_category_id = changes.get("category_id", rule.category_id)

    # Уже выбранный архивный счёт и прежняя категория остаются допустимыми: проверяются только новые значения
    if new_account_id != rule.account_id:
        field_errors.extend(check_rule_account_change(user, rule, new_account_id))

    if new_category_id != rule.category_id:
        field_errors.extend(check_rule_category_change(user, rule, new_category_id))

    if "end_date" in changes:
        field_errors.extend(check_end_date(rule.start_date, changes["end_date"]))

    return field_errors


def is_end_extended(old_end_date: date | None, new_end_date: date | None) -> bool:
    if old_end_date is None:
        return False

    return new_end_date is None or new_end_date > old_end_date


def is_account_archived_after(user: User, rule: RecurringRule, changes: dict[str, object]) -> bool:
    new_account_id = changes.get("account_id", rule.account_id)

    if new_account_id == rule.account_id:
        return rule.account.is_archived

    new_account = find_own_account(user, new_account_id)

    return new_account is not None and new_account.is_archived


def update_rule(user: User, rule_id: int, changes: dict[str, object]) -> RecurringRule:
    with transaction.atomic():
        rule = lock_rule(rule_id)

        if rule is None or rule.user_id != user.id:
            raise RuleNotFoundError

        raise_if_errors(check_rule_changes(user, rule, changes))

        today = user.get_today()
        will_be_active = changes.get("is_active", rule.is_active)
        is_enabling = will_be_active and not rule.is_active
        is_extending = "end_date" in changes and is_end_extended(rule.end_date, changes["end_date"])
        has_value_changes = any(field_name in changes for field_name in FIELDS_APPLIED_BEFORE_CHANGE)

        if is_enabling and is_account_archived_after(user, rule, changes):
            raise RuleAccountArchivedError

        # Выключение наступившие даты не применяет, даже если тот же запрос меняет другие поля
        if rule.is_active and will_be_active and has_value_changes:
            apply_due_dates(rule, today)

        for field_name, value in changes.items():
            setattr(rule, field_name, value)

        # При включении и продлении срока дата, ушедшая в прошлое, переносится на сегодня или позже: пропущенное не начисляется.
        # Если после переноса дата равна сегодняшней, она применяется в том же запросе
        is_restarting = will_be_active and (is_enabling or is_extending)

        if is_restarting and rule.next_date < today:
            rule.next_date = find_first_plan_date(rule.frequency, rule.day, today)

        if is_restarting:
            apply_due_dates(rule, today)

        rule.save()

    return rule
