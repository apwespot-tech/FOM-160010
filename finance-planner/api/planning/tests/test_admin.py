from datetime import date
from decimal import Decimal
from http import HTTPStatus

from django.test import Client
import pytest

from ledger.models import Category
from planning.models import Budget, Goal
from users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def budget(user: User, groceries: Category) -> Budget:
    return Budget.objects.create(user=user, category=groceries, month=date(2026, 11, 1), limit_amount=Decimal("1000.00"))


def test_admin_shows_budgets_read_only(admin_client: Client, budget: Budget) -> None:
    list_response = admin_client.get("/admin/planning/budget/")
    add_response = admin_client.get("/admin/planning/budget/add/")
    delete_response = admin_client.post(f"/admin/planning/budget/{budget.id}/delete/", {"post": "yes"})

    assert list_response.status_code == HTTPStatus.OK
    assert add_response.status_code == HTTPStatus.FORBIDDEN
    assert delete_response.status_code == HTTPStatus.FORBIDDEN
    assert Budget.objects.filter(id=budget.id).exists()


def test_admin_shows_goals_read_only(admin_client: Client, user: User) -> None:
    goal = Goal.objects.create(user=user, name="Отпуск", target_amount=Decimal("120000.00"), deadline=date(2027, 6, 1))
    list_response = admin_client.get("/admin/planning/goal/")
    change_response = admin_client.post(f"/admin/planning/goal/{goal.id}/change/", {"name": "Машина"})
    delete_response = admin_client.post(f"/admin/planning/goal/{goal.id}/delete/", {"post": "yes"})
    goal.refresh_from_db()

    assert list_response.status_code == HTTPStatus.OK
    assert change_response.status_code == HTTPStatus.FORBIDDEN
    assert delete_response.status_code == HTTPStatus.FORBIDDEN
    assert goal.name == "Отпуск"


def test_admin_deletes_user_with_budgets(admin_client: Client, user: User, budget: Budget) -> None:
    response = admin_client.post(f"/admin/users/user/{user.id}/delete/", {"post": "yes"})

    assert response.status_code == HTTPStatus.FOUND
    assert not Budget.objects.exists()
