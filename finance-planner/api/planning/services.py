from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from ledger.models import Category, CategoryKind
from ledger.services import CATEGORY_NOT_FOUND_MESSAGE, FieldErrors, find_visible_category
from planning.models import Budget
from users.models import User

BUDGET_CATEGORY_KIND_MESSAGE = "Бюджет заводится только по категории расходов"
BUDGET_TAKEN_MESSAGE = "На эту категорию бюджет месяца уже есть"
SAME_MONTH_MESSAGE = "Месяц назначения совпадает с исходным"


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
