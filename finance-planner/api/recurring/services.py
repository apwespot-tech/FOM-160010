from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import logging

from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from currencies.models import ExchangeRate
from ledger.models import Category, Operation, RecurringRule, RuleFrequency, WEEK_DAY_RANGE
from ledger.services import (
    ACCOUNT_CURRENCY_MISMATCH_MESSAGE,
    CATEGORY_NOT_FOUND_MESSAGE,
    check_selected_account,
    FieldErrors,
    find_fixed_rate,
    find_own_account,
    find_visible_category,
    LedgerRuleError,
    lock_own_accounts,
)
from recurring.schedule import find_first_plan_date, find_next_plan_date
from users.models import find_latest_today, User

logger = logging.getLogger(__name__)

UNIQUE_RULE_DATE_CONSTRAINT = "ledger_operation_unique_rule_date"
# Изменение этих полей у включённого правила сначала применяет наступившие даты по прежним значениям
FIELDS_APPLIED_BEFORE_CHANGE = ("name", "account_id", "category_id", "amount", "end_date")

WEEK_DAY_MESSAGE = "День недели от 1 до 7, где 1 значит понедельник"
END_BEFORE_START_MESSAGE = "Конец срока не может быть раньше начала"
NO_PLAN_DATES_MESSAGE = "В сроке правила нет ни одной плановой даты, начиная с сегодняшнего дня"
RULE_CATEGORY_KIND_MESSAGE = "Категорию правила можно сменить только на категорию того же вида"
RULE_RATE_MISSING_MESSAGE = "Курса валюты счёта на плановую дату нет"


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
    checked_count: int
    operation_count: int
    failed_count: int
    is_interrupted: bool = False


def raise_if_errors(field_errors: FieldErrors) -> None:
    if field_errors:
        raise RecurringRuleError(field_errors)


def is_past_end(plan_date: date, end_date: date | None) -> bool:
    return end_date is not None and plan_date > end_date


def is_rule_finished(rule: RecurringRule) -> bool:
    return is_past_end(rule.next_date, rule.end_date)


# На архивный счёт правило не начисляет ни в каком запросе: включённое правило на нём остаётся только после правки базы вручную
def is_rule_due(rule: RecurringRule, today: date) -> bool:
    is_waiting = rule.is_active and not is_rule_finished(rule)

    return is_waiting and rule.next_date <= today and not rule.account.is_archived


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


def find_rule_rate(rule: RecurringRule, planned_date: date) -> ExchangeRate | None:
    # Операция правила по счёту в валюте фиксирует курс на плановую дату, как операция, записанная вручную. Если курса нет,
    # правило не применяется: в запросе это ошибка у счёта, в планировщике запись в журнал и повтор при следующем запуске
    try:
        return find_fixed_rate(rule.account.currency, planned_date)
    except LedgerRuleError as error:
        raise RecurringRuleError([("account_id", RULE_RATE_MISSING_MESSAGE)]) from error


def create_rule_operation(rule: RecurringRule, planned_date: date) -> bool:
    exchange_rate = find_rule_rate(rule, planned_date)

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
                exchange_rate=exchange_rate,
            )
    except IntegrityError as error:
        # Параллельные запуски выстраивает в очередь блокировка строки правила, и второй видит уже сдвинутую next_date.
        # Сюда доходит дата, которую уже начислили, а next_date потом вернули назад вручную или из-за ошибки в коде.
        # Второй раз она не начисляется, и правило идёт дальше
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


def lock_rule(rule_id: int, owner: User | None = None) -> RecurringRule | None:
    # Блокируется только строка правила: счёт, категория и владелец читаются тем же запросом без блокировки
    rules = RecurringRule.objects.select_for_update(of=("self",)).select_related("user", "account", "category").filter(id=rule_id)

    # Запрос из API ищет правило среди своих, иначе чужое правило оставалось бы заблокированным до ответа 404
    if owner is not None:
        rules = rules.filter(user=owner)

    return rules.first()


def disable_rule_of_archived_account(rule: RecurringRule) -> None:
    # Перенос счёта в архив выключает его правила. Если правило всё же осталось включённым, например после правки базы вручную,
    # планировщик выключает его сам и не пишет операции на архивный счёт
    rule.is_active = False
    rule.save(update_fields=["is_active"])
    logger.warning("Правило %s выключено: его счёт в архиве", rule.id)


def apply_rule(rule_id: int) -> int:
    # Каждое правило применяется в своей транзакции под блокировкой строки: параллельный запуск ждёт, а не начисляет те же даты
    with transaction.atomic():
        rule = lock_rule(rule_id)

        if rule is None:
            return 0

        if rule.is_active and rule.account.is_archived:
            disable_rule_of_archived_account(rule)

            return 0

        previous_next_date = rule.next_date
        created_count = apply_due_dates(rule, rule.user.get_today())

        # Правило из списка кандидатов, чья дата у владельца ещё не наступила, не меняется, и пустой UPDATE не нужен
        if rule.next_date != previous_next_date:
            rule.save(update_fields=["next_date"])

    return created_count


def list_due_rule_ids() -> list[int]:
    # Позже самого восточного «сегодня» плановых дат, наступивших хоть у кого-то, нет
    latest_today = find_latest_today(timezone.now())
    is_within_term = Q(end_date__isnull=True) | Q(end_date__gte=F("next_date"))
    due_rules = RecurringRule.objects.filter(is_within_term, is_active=True, next_date__lte=latest_today).order_by("id")

    return list(due_rules.values_list("id", flat=True))


def apply_due_rules(should_stop: Callable[[], bool] | None = None) -> RuleRunResult:
    # Кандидаты отобраны по самому восточному поясу, поэтому проверенных правил бывает больше, чем применённых
    rule_ids = list_due_rule_ids()
    checked_count = 0
    operation_count = 0
    failed_count = 0
    is_interrupted = False

    for rule_id in rule_ids:
        # Остановка проверяется между правилами: у каждого правила своя транзакция, и прерванный прогон ничего не оставляет
        # наполовину. Остальные правила применятся при следующем запуске
        if should_stop is not None and should_stop():
            is_interrupted = True

            break

        checked_count += 1

        # Ошибка одного правила пишется в журнал и не мешает остальным. Его next_date откатывается вместе с транзакцией,
        # и правило применится при следующем запуске. Ожидаемый отказ, например курса на плановую дату ещё нет, пишется
        # одной строкой: трассировка нужна только неожиданной ошибке
        try:
            operation_count += apply_rule(rule_id)
        except RecurringRuleError as error:
            rule_messages = ", ".join(message for _, message in error.field_errors)
            logger.warning("Правило %s не применилось и будет применено при следующем запуске: %s", rule_id, rule_messages)
            failed_count += 1
        except Exception:
            logger.exception("Правило %s не применилось и будет применено при следующем запуске", rule_id)
            failed_count += 1

    return RuleRunResult(checked_count=checked_count, operation_count=operation_count, failed_count=failed_count, is_interrupted=is_interrupted)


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

    # Правило, в сроке которого не осталось ни одной плановой даты, ничего бы не начислило
    if is_past_end(next_date, end_date):
        raise RecurringRuleError([("end_date", NO_PLAN_DATES_MESSAGE)])

    try:
        with transaction.atomic():
            # Строка счёта блокируется до записи правила. Перенос этого счёта в архив в другой вкладке ждёт фиксации
            # и затем выключает и новое правило, а если архив успел раньше, правило не создаётся
            locked_account = lock_own_accounts(user, {account_id}).get(account_id)
            raise_if_errors(check_selected_account(locked_account))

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


def lock_target_account(user: User, account_id: int, is_enabling: bool) -> None:
    # Счёт блокируется, когда правило включается или переходит на другой счёт. Перенос этого счёта в архив в другой вкладке
    # ждёт фиксации и затем выключает правило, а если архив успел раньше, правило видит его здесь. Включённое правило на прежнем
    # счёте счёт не блокирует: архив и так выключит его после фиксации, а встречные блокировки привели бы к взаимной блокировке
    locked_account = lock_own_accounts(user, {account_id}).get(account_id)

    if is_enabling and locked_account is not None and locked_account.is_archived:
        raise RuleAccountArchivedError

    raise_if_errors(check_selected_account(locked_account))


def change_rule(user: User, rule_id: int, changes: dict[str, object]) -> RecurringRule:
    with transaction.atomic():
        rule = lock_rule(rule_id, owner=user)

        if rule is None:
            raise RuleNotFoundError

        raise_if_errors(check_rule_changes(user, rule, changes))

        today = user.get_today()
        new_account_id = changes.get("account_id", rule.account_id)
        will_be_active = changes.get("is_active", rule.is_active)
        is_enabling = will_be_active and not rule.is_active
        is_account_changing = new_account_id != rule.account_id
        is_extending = "end_date" in changes and is_end_extended(rule.end_date, changes["end_date"])
        has_value_changes = any(field_name in changes for field_name in FIELDS_APPLIED_BEFORE_CHANGE)
        needs_account_lock = will_be_active and (is_enabling or is_account_changing)
        # Выключение наступившие даты не применяет, даже если тот же запрос меняет другие поля
        should_apply_old_values = rule.is_active and will_be_active and has_value_changes

        if needs_account_lock:
            lock_target_account(user, new_account_id, is_enabling)

        if should_apply_old_values:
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


def recheck_changed_references(user: User, rule_id: int, changes: dict[str, object]) -> FieldErrors:
    # Транзакция откатилась, и правило в базе прежнее: заново проверяются только значения, которые запрос менял
    rule = RecurringRule.objects.for_user(user).filter(id=rule_id).first()

    if rule is None:
        return []

    return check_rule_changes(user, rule, changes)


def update_rule(user: User, rule_id: int, changes: dict[str, object]) -> RecurringRule:
    try:
        return change_rule(user, rule_id, changes)
    except IntegrityError as error:
        # Внешний ключ проверяется при фиксации транзакции: новую категорию могли удалить между проверкой и записью
        reference_errors = recheck_changed_references(user, rule_id, changes)

        if reference_errors:
            raise RecurringRuleError(reference_errors) from error

        raise


def delete_rule(user: User, rule_id: int) -> None:
    # Правило блокируется до удаления. Прогон планировщика или правка в другой вкладке либо успевают записать операцию раньше,
    # и Django отвязывает и её, либо ждут фиксации и потом правила уже не находят. Иначе операция, вставленная между отвязкой
    # и удалением, нарушила бы внешний ключ при фиксации, и ответ был бы 500
    with transaction.atomic():
        rule = lock_rule(rule_id, owner=user)

        if rule is None:
            raise RuleNotFoundError

        # Django отвязывает операции правила в той же транзакции: они остаются в истории без ссылки на правило
        rule.delete()
