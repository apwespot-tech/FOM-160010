from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Status

from planning import services
from planning.models import Budget
from planning.months import first_day_of_month
from planning.schemas import BudgetCopyInput, BudgetCreateInput, BudgetListOut, BudgetMonthOut, BudgetOut, BudgetUpdateInput, PlannerMonth

budgets_router = Router(tags=["Бюджеты"])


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
