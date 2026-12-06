from datetime import date

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Status
from ninja.errors import ValidationError

from ledger.schemas import PERIOD_ORDER_MESSAGE
from planning import services
from planning.models import Budget, Goal
from planning.months import first_day_of_month
from planning.schemas import (
    BudgetCopyInput,
    BudgetCreateInput,
    BudgetListOut,
    BudgetMonthOut,
    BudgetOut,
    BudgetUpdateInput,
    GoalCreateInput,
    GoalListOut,
    GoalOut,
    GoalUpdateInput,
    PlannerMonth,
    SummaryOut,
)
from users.schemas import PlannerDate

PERIOD_PAIR_MESSAGE = "Начало и конец периода передаются вместе"

budgets_router = Router(tags=["Бюджеты"])
goals_router = Router(tags=["Цели"])
summary_router = Router(tags=["Сводка"])


@budgets_router.get("", response={200: BudgetMonthOut}, summary="Бюджеты месяца с потраченным и остатком")
def list_budgets(request: HttpRequest, month: PlannerMonth | None = None) -> dict[str, object]:
    # Без параметра берётся текущий месяц пользователя, а не сервера
    month_start = month if month is not None else first_day_of_month(request.user.get_today())
    budgets = Budget.objects.for_user(request.user).for_month(month_start).order_by("id")

    return {"month": month_start, "items": budgets}


@budgets_router.post("", response={201: BudgetOut}, summary="Задать лимит категории на месяц")
def create_budget(request: HttpRequest, payload: BudgetCreateInput) -> Status[Budget]:
    budget = services.create_budget(request.user, payload.category_id, payload.month, payload.limit_amount)

    return Status(201, budget)


# Маршрут переноса объявлен раньше маршрутов с номером бюджета: иначе путь /copy достался бы шаблону /{budget_id}
@budgets_router.post("/copy", response={200: BudgetListOut}, summary="Перенести лимиты из одного месяца в другой")
def copy_budgets(request: HttpRequest, payload: BudgetCopyInput) -> dict[str, object]:
    budgets = services.copy_budgets(request.user, payload.source_month, payload.target_month)

    return {"items": budgets}


@budgets_router.patch("/{budget_id}", response={200: BudgetOut}, summary="Изменить лимит")
def update_budget(request: HttpRequest, budget_id: int, payload: BudgetUpdateInput) -> Budget:
    budget = get_object_or_404(Budget.objects.for_user(request.user), id=budget_id)
    changes = payload.model_dump(exclude_unset=True)

    return services.update_budget(request.user, budget, changes)


@budgets_router.delete("/{budget_id}", response={204: None}, summary="Удалить бюджет")
def delete_budget(request: HttpRequest, budget_id: int) -> Status[None]:
    budget = get_object_or_404(Budget.objects.for_user(request.user), id=budget_id)
    budget.delete()

    return Status(204, None)


@goals_router.get("", response={200: GoalListOut}, summary="Цели с прогрессом")
def list_goals(request: HttpRequest) -> dict[str, object]:
    return {"items": services.describe_goals(request.user)}


@goals_router.post("", response={201: GoalOut}, summary="Создать цель")
def create_goal(request: HttpRequest, payload: GoalCreateInput) -> Status[dict[str, object]]:
    goal = services.create_goal(
        request.user,
        name=payload.name,
        target_amount=payload.target_amount,
        deadline=payload.deadline,
        account_id=payload.account_id,
        saved_amount=payload.saved_amount,
    )

    return Status(201, goal)


@goals_router.get("/{goal_id}", response={200: GoalOut}, summary="Одна цель")
def read_goal(request: HttpRequest, goal_id: int) -> dict[str, object]:
    goal = get_object_or_404(Goal.objects.for_user(request.user).with_current_amount(), id=goal_id)

    return services.describe_goal(goal, request.user.get_today())


@goals_router.patch("/{goal_id}", response={200: GoalOut}, summary="Изменить цель")
def update_goal(request: HttpRequest, goal_id: int, payload: GoalUpdateInput) -> dict[str, object]:
    goal = get_object_or_404(Goal.objects.for_user(request.user), id=goal_id)
    changes = payload.model_dump(exclude_unset=True)

    return services.update_goal(request.user, goal, changes)


@goals_router.delete("/{goal_id}", response={204: None}, summary="Удалить цель")
def delete_goal(request: HttpRequest, goal_id: int) -> Status[None]:
    goal = get_object_or_404(Goal.objects.for_user(request.user), id=goal_id)
    goal.delete()

    return Status(204, None)


def build_query_error(parameter_name: str, message: str) -> dict[str, object]:
    return {"type": "planner_rule", "loc": ["query", parameter_name], "msg": message}


def read_summary_period(request: HttpRequest, date_from: date | None, date_to: date | None) -> tuple[date, date]:
    if date_from is None and date_to is None:
        return services.read_current_month_period(request.user)

    # Ошибка ставится у того параметра, которого не хватает, как у ошибок ввода от Pydantic
    if date_from is None or date_to is None:
        missing_parameter = "date_from" if date_from is None else "date_to"

        raise ValidationError([build_query_error(missing_parameter, PERIOD_PAIR_MESSAGE)])

    if date_from > date_to:
        raise ValidationError([build_query_error("date_to", PERIOD_ORDER_MESSAGE)])

    return date_from, date_to


@summary_router.get("", response={200: SummaryOut}, summary="Сводка за период")
def read_summary(request: HttpRequest, date_from: PlannerDate | None = None, date_to: PlannerDate | None = None) -> dict[str, object]:
    period_start, period_end = read_summary_period(request, date_from, date_to)

    return services.build_summary(request.user, period_start, period_end)
