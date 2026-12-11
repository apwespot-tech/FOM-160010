from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum, Value
from django.db.models.functions import Coalesce

from ledger.models import (
    Account,
    AccountKind,
    build_money_field,
    build_rub_amount,
    Category,
    CategoryKind,
    DEFAULT_CURRENCY,
    Operation,
    OperationKind,
    Transfer,
)
from ledger.services import (
    CATEGORY_NOT_FOUND_MESSAGE,
    check_selected_account,
    FieldErrors,
    find_own_account,
    find_visible_category,
    list_accounts_with_balances,
    sum_rub_balances,
)
from planning.models import Budget, Goal
from planning.months import count_months_between, first_day_of_month, next_month_start
from users.models import User

BUDGET_CATEGORY_KIND_MESSAGE = "Бюджет заводится только по категории расходов"
BUDGET_TAKEN_MESSAGE = "На эту категорию бюджет месяца уже есть"
SAME_MONTH_MESSAGE = "Месяц назначения совпадает с исходным"
GOAL_ACCOUNT_CURRENCY_MESSAGE = "Цель привязывается только к рублёвому счёту"
GOAL_ACCOUNT_KIND_MESSAGE = "Цель привязывается только к накопительному счёту"
GOAL_ACCOUNT_TAKEN_MESSAGE = "К этому счёту уже привязана цель"

CENT = Decimal("0.01")
FULL_PERCENT = Decimal("100")
ZERO_AMOUNT = Decimal("0")
MIN_MONTH_COUNT = 1


@dataclass(frozen=True)
class GoalProgress:
    current_amount: Decimal
    remaining_amount: Decimal
    progress_percent: int
    months_left: int
    monthly_amount: Decimal
    is_reached: bool
    is_overdue: bool


class PlanningRuleError(Exception):
    def __init__(self, field_errors: FieldErrors) -> None:
        super().__init__(field_errors)
        self.field_errors = field_errors


def raise_if_errors(field_errors: FieldErrors) -> None:
    if field_errors:
        raise PlanningRuleError(field_errors)


def read_budget(user: User, budget_id: int, month_start: date) -> Budget:
    return Budget.objects.for_user(user).for_month(month_start).get(id=budget_id)


def check_budget_category(category: Category | None) -> FieldErrors:
    if category is None:
        return [("category_id", CATEGORY_NOT_FOUND_MESSAGE)]

    if category.kind != CategoryKind.EXPENSE:
        return [("category_id", BUDGET_CATEGORY_KIND_MESSAGE)]

    return []


def is_budget_taken(user: User, category_id: int, month_start: date) -> bool:
    return Budget.objects.for_user(user).filter(category_id=category_id, month=month_start).exists()


def create_budget(user: User, category_id: int, month_start: date, limit_amount: Decimal) -> Budget:
    category = find_visible_category(user, category_id)
    raise_if_errors(check_budget_category(category))

    if is_budget_taken(user, category_id, month_start):
        raise PlanningRuleError([("category_id", BUDGET_TAKEN_MESSAGE)])

    try:
        with transaction.atomic():
            budget = Budget.objects.create(user=user, category=category, month=month_start, limit_amount=limit_amount)
    except IntegrityError as error:
        # Между проверкой и записью бюджет той же категории могли завести в другой вкладке, а свою категорию удалить
        if is_budget_taken(user, category_id, month_start):
            raise PlanningRuleError([("category_id", BUDGET_TAKEN_MESSAGE)]) from error

        current_category = find_visible_category(user, category_id)
        raise_if_errors(check_budget_category(current_category))

        raise

    return read_budget(user, budget.id, month_start)


def update_budget(user: User, budget: Budget, changes: dict[str, object]) -> Budget:
    for field_name, value in changes.items():
        setattr(budget, field_name, value)

    if changes:
        budget.save(update_fields=list(changes))

    return read_budget(user, budget.id, budget.month)


def copy_budgets(user: User, source_month: date, target_month: date) -> list[Budget]:
    if source_month == target_month:
        raise PlanningRuleError([("target_month", SAME_MONTH_MESSAGE)])

    source_budgets = Budget.objects.for_user(user).filter(month=source_month).order_by("id")
    taken_category_ids = set(Budget.objects.for_user(user).filter(month=target_month).values_list("category_id", flat=True))
    created_ids = []

    for source_budget in source_budgets:
        if source_budget.category_id in taken_category_ids:
            continue

        # Каждый бюджет пишется своей транзакцией: если его категорию за это время заняли или удалили в другой вкладке,
        # перенос пропускает только её, а остальные лимиты переносит
        try:
            with transaction.atomic():
                copied_budget = Budget.objects.create(
                    user=user,
                    category_id=source_budget.category_id,
                    month=target_month,
                    limit_amount=source_budget.limit_amount,
                )
        except IntegrityError:
            # Пропускается только известная причина: категорию за это время заняли или удалили. Другая ошибка поднимается выше
            is_category_gone = find_visible_category(user, source_budget.category_id) is None

            if is_category_gone or is_budget_taken(user, source_budget.category_id, target_month):
                continue

            raise

        created_ids.append(copied_budget.id)

    copied_budgets = (
        Budget.objects
        .for_user(user)
        .for_month(target_month)
        .filter(id__in=created_ids)
        .order_by("id")
    )

    return list(copied_budgets)


def measure_goal_progress(target_amount: Decimal, current_amount: Decimal, deadline: date, today: date) -> GoalProgress:
    remaining_amount = max(target_amount - current_amount, ZERO_AMOUNT)
    share_percent = (current_amount * FULL_PERCENT / target_amount).to_integral_value(rounding=ROUND_FLOOR)
    # Месяцы считаются календарные: при сроке в текущем месяце остаётся ноль месяцев, а откладывать нужно весь остаток сразу
    current_month_start = first_day_of_month(today)
    deadline_month_start = first_day_of_month(deadline)
    months_left = max(count_months_between(current_month_start, deadline_month_start), 0)
    month_count = max(months_left, MIN_MONTH_COUNT)
    monthly_amount = (remaining_amount / month_count).quantize(CENT, rounding=ROUND_CEILING)
    is_reached = current_amount >= target_amount
    is_overdue = deadline < today and not is_reached
    progress_percent = max(int(share_percent), 0)

    return GoalProgress(
        current_amount=current_amount,
        remaining_amount=remaining_amount,
        progress_percent=progress_percent,
        months_left=months_left,
        monthly_amount=monthly_amount,
        is_reached=is_reached,
        is_overdue=is_overdue,
    )


def describe_goal(goal: Goal, today: date) -> dict[str, object]:
    progress = measure_goal_progress(goal.target_amount, goal.current_amount, goal.deadline, today)

    goal_fields = {
        "id": goal.id,
        "name": goal.name,
        "target_amount": goal.target_amount,
        "deadline": goal.deadline,
        "account_id": goal.account_id,
        "saved_amount": goal.saved_amount,
        "created_at": goal.created_at,
    }

    return goal_fields | asdict(progress)


def describe_goals(user: User) -> list[dict[str, object]]:
    goals = Goal.objects.for_user(user).with_current_amount().order_by("deadline", "id")
    today = user.get_today()

    return [describe_goal(goal, today) for goal in goals]


def read_goal_description(user: User, goal_id: int) -> dict[str, object]:
    goal = Goal.objects.for_user(user).with_current_amount().get(id=goal_id)

    return describe_goal(goal, user.get_today())


def is_account_taken_by_goal(account: Account, goal_id: int | None) -> bool:
    other_goals = Goal.objects.filter(account=account)

    if goal_id is not None:
        other_goals = other_goals.exclude(id=goal_id)

    return other_goals.exists()


def check_goal_account(user: User, account_id: int, goal_id: int | None = None) -> FieldErrors:
    account = find_own_account(user, account_id)
    account_errors = check_selected_account(account)

    if account_errors:
        return account_errors

    if account.currency != DEFAULT_CURRENCY:
        return [("account_id", GOAL_ACCOUNT_CURRENCY_MESSAGE)]

    if account.kind != AccountKind.SAVINGS:
        return [("account_id", GOAL_ACCOUNT_KIND_MESSAGE)]

    if is_account_taken_by_goal(account, goal_id):
        return [("account_id", GOAL_ACCOUNT_TAKEN_MESSAGE)]

    return []


def save_goal(goal: Goal, update_fields: list[str] | None = None) -> None:
    try:
        with transaction.atomic():
            goal.save(update_fields=update_fields)
    except IntegrityError as error:
        # Между проверкой и записью счёт могли удалить или привязать к другой цели в соседней вкладке
        if goal.account_id is not None:
            account_errors = check_goal_account(goal.user, goal.account_id, goal.id)

            if account_errors:
                raise PlanningRuleError(account_errors) from error

        raise


def create_goal(
    user: User,
    name: str,
    target_amount: Decimal,
    deadline: date,
    account_id: int | None,
    saved_amount: Decimal,
) -> dict[str, object]:
    if account_id is not None:
        raise_if_errors(check_goal_account(user, account_id))

    goal = Goal(user=user, name=name, target_amount=target_amount, deadline=deadline, account_id=account_id, saved_amount=saved_amount)
    save_goal(goal)

    return read_goal_description(user, goal.id)


def update_goal(user: User, goal: Goal, changes: dict[str, object]) -> dict[str, object]:
    new_account_id = changes.get("account_id", goal.account_id)

    # Уже привязанный счёт остаётся допустимым, даже если он ушёл в архив: проверяется только новый счёт
    if new_account_id is not None and new_account_id != goal.account_id:
        raise_if_errors(check_goal_account(user, new_account_id, goal.id))

    for field_name, value in changes.items():
        setattr(goal, field_name, value)

    if changes:
        save_goal(goal, update_fields=list(changes))

    return read_goal_description(user, goal.id)


def read_current_month_period(user: User) -> tuple[date, date]:
    # Период сводки по умолчанию: текущий месяц пользователя целиком, с первого по последний день
    month_start = first_day_of_month(user.get_today())
    month_end = next_month_start(month_start) - timedelta(days=1)

    return month_start, month_end


def build_zero_amount() -> Value:
    return Value(ZERO_AMOUNT, output_field=build_money_field())


def sum_total_balance(user: User) -> Decimal:
    # Общий баланс равен сумме балансов на странице счетов: остаток каждого счёта в валюте пересчитан в рубли по последнему
    # курсу. Переводы между своими счетами сокращаются сами, а курсовая разница остаётся в остатках
    accounts = list_accounts_with_balances(user)

    return sum_rub_balances(accounts)


def sum_period_totals(user: User, date_from: date, date_to: date) -> dict[str, Decimal]:
    # Переводы между своими счетами в доходы и расходы не входят: суммируются только два вида операций.
    # Операция в валюте входит своим рублёвым эквивалентом по зафиксированному курсу
    period_operations = Operation.objects.for_user(user).filter(date__gte=date_from, date__lte=date_to)

    rub_amount = build_rub_amount()
    zero_amount = build_zero_amount()
    income_filter = Q(kind=OperationKind.INCOME)
    expense_filter = Q(kind=OperationKind.EXPENSE)
    income_sum = Coalesce(Sum(rub_amount, filter=income_filter), zero_amount)
    expense_sum = Coalesce(Sum(rub_amount, filter=expense_filter), zero_amount)

    return period_operations.aggregate(income_total=income_sum, expense_total=expense_sum)


def list_expenses_by_category(user: User, date_from: date, date_to: date) -> list[dict[str, object]]:
    period_expenses = Operation.objects.for_user(user).filter(kind=OperationKind.EXPENSE, date__gte=date_from, date__lte=date_to)
    category_sum = Sum(build_rub_amount())

    category_totals = (
        period_expenses
        .values("category_id")
        .annotate(amount=category_sum)
        .order_by("-amount", "category_id")
    )

    return list(category_totals)


def sum_exchange_difference(user: User, date_from: date, date_to: date) -> Decimal:
    # Курсовая разница хранится в переводе и в расходы не входит: сводка отдаёт её отдельной цифрой
    period_transfers = Transfer.objects.for_user(user).filter(date__gte=date_from, date__lte=date_to)
    difference_sum = Coalesce(Sum("exchange_difference"), build_zero_amount())

    return period_transfers.aggregate(total=difference_sum)["total"]


def build_summary(user: User, date_from: date, date_to: date) -> dict[str, object]:
    # Доходы, расходы, категории и курсовую разницу считают агрегатные запросы PostgreSQL, а общий баланс складывается
    # из остатков счетов, как на странице счетов. Интерфейс ничего не складывает сам
    period_totals = sum_period_totals(user, date_from, date_to)
    budget_month = first_day_of_month(date_to)

    return {
        "date_from": date_from,
        "date_to": date_to,
        "total_balance": sum_total_balance(user),
        "income_total": period_totals["income_total"],
        "expense_total": period_totals["expense_total"],
        "expenses_by_category": list_expenses_by_category(user, date_from, date_to),
        "exchange_difference": sum_exchange_difference(user, date_from, date_to),
        "budgets": list(Budget.objects.for_user(user).for_month(budget_month).order_by("id")),
        "goals": describe_goals(user),
    }
