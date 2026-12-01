from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from django.db import IntegrityError, transaction

from ledger.models import Account, AccountKind, Category, CategoryKind, DEFAULT_CURRENCY
from ledger.services import CATEGORY_NOT_FOUND_MESSAGE, check_selected_account, FieldErrors, find_own_account, find_visible_category
from planning.models import Budget, Goal
from planning.months import count_months_between, first_day_of_month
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

        raise_if_errors(check_budget_category(find_visible_category(user, category_id)))

        raise

    return read_budget(user, budget.id, month_start)


def update_budget(budget: Budget, changes: dict[str, object]) -> Budget:
    for field_name, value in changes.items():
        setattr(budget, field_name, value)

    if changes:
        budget.save(update_fields=list(changes))

    return read_budget(budget.user, budget.id, budget.month)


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
            continue

        created_ids.append(copied_budget.id)

    return list(Budget.objects.for_user(user).for_month(target_month).filter(id__in=created_ids).order_by("id"))


def measure_goal_progress(target_amount: Decimal, current_amount: Decimal, deadline: date, today: date) -> GoalProgress:
    remaining_amount = max(target_amount - current_amount, ZERO_AMOUNT)
    share_percent = (current_amount * FULL_PERCENT / target_amount).to_integral_value(rounding=ROUND_FLOOR)
    # Месяцы считаются календарные: при сроке в текущем месяце остаётся ноль месяцев, а откладывать нужно весь остаток сразу
    months_left = max(count_months_between(first_day_of_month(today), first_day_of_month(deadline)), 0)
    month_count = max(months_left, MIN_MONTH_COUNT)
    monthly_amount = (remaining_amount / month_count).quantize(CENT, rounding=ROUND_CEILING)
    is_reached = current_amount >= target_amount
    is_overdue = deadline < today and not is_reached

    return GoalProgress(
        current_amount=current_amount,
        remaining_amount=remaining_amount,
        progress_percent=max(int(share_percent), 0),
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
