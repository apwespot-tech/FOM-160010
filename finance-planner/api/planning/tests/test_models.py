from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
import pytest

from ledger.models import Category
from planning.models import Budget
from users.models import User

pytestmark = pytest.mark.django_db

NOVEMBER = date(2026, 11, 1)


def create_budget(user: User, category: Category, month: date = NOVEMBER, limit_amount: str = "20000.00") -> Budget:
    return Budget.objects.create(user=user, category=category, month=month, limit_amount=Decimal(limit_amount))


def test_budget_is_unique_for_category_and_month(user: User, groceries: Category) -> None:
    create_budget(user, groceries)

    with pytest.raises(IntegrityError, match="planning_budget_unique_month_category"), transaction.atomic():
        create_budget(user, groceries, limit_amount="100.00")


def test_budgets_repeat_across_months_and_users(user: User, other_user: User, groceries: Category) -> None:
    create_budget(user, groceries)
    create_budget(user, groceries, month=date(2026, 12, 1))
    create_budget(other_user, groceries)

    assert Budget.objects.count() == 3


def test_budget_month_starts_on_first_day(user: User, groceries: Category) -> None:
    with pytest.raises(IntegrityError, match="planning_budget_month_first_day"), transaction.atomic():
        create_budget(user, groceries, month=date(2026, 11, 2))


@pytest.mark.parametrize("limit_amount", ["0.00", "-5.00"])
def test_budget_limit_must_be_positive(user: User, groceries: Category, limit_amount: str) -> None:
    with pytest.raises(IntegrityError, match="planning_budget_limit_positive"), transaction.atomic():
        create_budget(user, groceries, limit_amount=limit_amount)


def test_category_deletion_removes_its_budgets(user: User) -> None:
    hobby = Category.objects.create(user=user, name="Хобби", kind="expense")
    create_budget(user, hobby)
    hobby.delete()

    assert not Budget.objects.exists()


def test_user_deletion_removes_budgets(user: User, groceries: Category) -> None:
    create_budget(user, groceries)
    user.delete()

    assert not Budget.objects.exists()
