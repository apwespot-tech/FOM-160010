from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Status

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
)

budgets_router = Router(tags=["Бюджеты"])
goals_router = Router(tags=["Цели"])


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

    return services.update_budget(budget, changes)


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
