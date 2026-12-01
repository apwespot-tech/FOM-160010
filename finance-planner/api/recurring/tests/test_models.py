from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
import pytest

from ledger.models import Account, Category, Operation, RecurringRule
from recurring.tests.factories import make_rule

pytestmark = pytest.mark.django_db

PLANNED_DATE = date(2026, 11, 5)


def make_rule_operation(rule: RecurringRule, planned_date: date | None = PLANNED_DATE) -> Operation:
    return Operation.objects.create(
        user=rule.user,
        account=rule.account,
        category=rule.category,
        kind="expense",
        amount=rule.amount,
        date=PLANNED_DATE,
        recurring_rule=rule,
        planned_date=planned_date,
    )


@pytest.mark.parametrize(
    ("values", "constraint_name"),
    [
        ({"amount": Decimal("0.00")}, "ledger_recurringrule_amount_positive"),
        ({"frequency": "monthly", "day": 32}, "ledger_recurringrule_day_valid"),
        ({"frequency": "weekly", "day": 8}, "ledger_recurringrule_day_valid"),
        ({"frequency": "daily", "day": 1}, "ledger_recurringrule_day_valid"),
        ({"end_date": date(2025, 12, 31)}, "ledger_recurringrule_end_after_start"),
        ({"next_date": date(2025, 12, 31)}, "ledger_recurringrule_next_after_start"),
    ],
    ids=["amount-zero", "month-day-32", "week-day-8", "unknown-frequency", "end-before-start", "next-before-start"],
)
def test_rule_constraints(card_account: Account, groceries: Category, values: dict[str, object], constraint_name: str) -> None:
    with pytest.raises(IntegrityError, match=constraint_name), transaction.atomic():
        make_rule(card_account, groceries, **values)


def test_rule_charges_a_planned_date_once(card_account: Account, groceries: Category) -> None:
    rule = make_rule(card_account, groceries)
    make_rule_operation(rule)

    with pytest.raises(IntegrityError, match="ledger_operation_unique_rule_date"), transaction.atomic():
        make_rule_operation(rule)


def test_rule_operation_has_a_planned_date(card_account: Account, groceries: Category) -> None:
    rule = make_rule(card_account, groceries)

    with pytest.raises(IntegrityError, match="ledger_operation_rule_has_planned_date"), transaction.atomic():
        make_rule_operation(rule, planned_date=None)


def test_rule_deletion_keeps_operations(card_account: Account, groceries: Category) -> None:
    rule = make_rule(card_account, groceries)
    operation = make_rule_operation(rule)
    rule.delete()
    operation.refresh_from_db()

    assert operation.recurring_rule_id is None
    assert operation.planned_date == PLANNED_DATE


def test_account_and_category_of_a_rule_are_kept(card_account: Account) -> None:
    hobby = Category.objects.create(user=card_account.user, name="Хобби", kind="expense")
    make_rule(card_account, hobby)

    with pytest.raises(RestrictedError), transaction.atomic():
        card_account.delete()

    with pytest.raises(RestrictedError), transaction.atomic():
        hobby.delete()
