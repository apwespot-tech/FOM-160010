from django.db.models import QuerySet
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Status

from ledger.models import RecurringRule
from recurring import services
from recurring.schemas import RecurringRuleCreateInput, RecurringRuleListOut, RecurringRuleOut, RecurringRuleUpdateInput

rules_router = Router(tags=["Периодические правила"])


def read_own_rules(request: HttpRequest) -> QuerySet[RecurringRule]:
    return RecurringRule.objects.for_user(request.user).select_related("category")


@rules_router.get("", response={200: RecurringRuleListOut}, summary="Периодические правила")
def list_rules(request: HttpRequest) -> dict[str, object]:
    rules = read_own_rules(request).order_by("id")

    return {"items": [services.describe_rule(rule) for rule in rules]}


@rules_router.post("", response={201: RecurringRuleOut}, summary="Создать правило")
def create_rule(request: HttpRequest, payload: RecurringRuleCreateInput) -> Status[dict[str, object]]:
    rule = services.create_rule(
        request.user,
        name=payload.name,
        account_id=payload.account_id,
        category_id=payload.category_id,
        amount=payload.amount,
        frequency=payload.frequency,
        day=payload.day,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )

    return Status(201, services.describe_rule(rule))


@rules_router.get("/{rule_id}", response={200: RecurringRuleOut}, summary="Одно правило")
def read_rule(request: HttpRequest, rule_id: int) -> dict[str, object]:
    rule = get_object_or_404(read_own_rules(request), id=rule_id)

    return services.describe_rule(rule)


@rules_router.patch("/{rule_id}", response={200: RecurringRuleOut}, summary="Изменить, выключить или включить правило")
def update_rule(request: HttpRequest, rule_id: int, payload: RecurringRuleUpdateInput) -> dict[str, object]:
    changes = payload.model_dump(exclude_unset=True)
    rule = services.update_rule(request.user, rule_id, changes)

    return services.describe_rule(rule)


@rules_router.delete("/{rule_id}", response={204: None}, summary="Удалить правило, операции остаются")
def delete_rule(request: HttpRequest, rule_id: int) -> Status[None]:
    rule = get_object_or_404(RecurringRule.objects.for_user(request.user), id=rule_id)
    # Django отвязывает операции правила в той же транзакции: они остаются в истории без ссылки на правило
    rule.delete()

    return Status(204, None)
