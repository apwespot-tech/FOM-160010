from collections.abc import Iterator
from datetime import datetime, UTC
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
import pytest

from ledger.models import Account, Operation, RecurringRule, Transfer
from planning.models import Budget, Goal
from planning.services import build_summary, read_current_month_period
from users.models import User

pytestmark = pytest.mark.django_db

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "quiet-river-2026"
# Полдень 6 декабря в Екатеринбурге: последний курс доллара в сохранённом файле установлен на 5 декабря
DEMO_NOW = datetime(2026, 12, 6, 7, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def frozen_demo_now() -> Iterator[None]:
    with mock.patch("django.utils.timezone.now", return_value=DEMO_NOW):
        yield


def seed_demo(username: str = DEMO_USERNAME, password: str = DEMO_PASSWORD) -> str:
    output = StringIO()
    call_command("seed_demo", "--username", username, "--password", password, stdout=output)

    return output.getvalue()


def count_demo_rows(user: User) -> dict[str, int]:
    return {
        "accounts": Account.objects.filter(user=user).count(),
        "operations": Operation.objects.filter(user=user).count(),
        "transfers": Transfer.objects.filter(user=user).count(),
        "budgets": Budget.objects.filter(user=user).count(),
        "goals": Goal.objects.filter(user=user).count(),
        "rules": RecurringRule.objects.filter(user=user).count(),
    }


def test_demo_fills_every_block_of_the_summary() -> None:
    output = seed_demo()
    user = User.objects.get(username=DEMO_USERNAME)
    date_from, date_to = read_current_month_period(user)
    summary = build_summary(user, date_from, date_to)
    exceeded_budgets = [budget for budget in summary["budgets"] if budget.is_exceeded]
    currency_transfer = Transfer.objects.get(user=user, to_account__currency="USD")
    rows = count_demo_rows(user)
    operation_count = rows.pop("operations")

    assert output.startswith("Пользователь demo: 4 счёта")
    assert user.check_password(DEMO_PASSWORD)
    assert rows == {"accounts": 4, "transfers": 2, "budgets": 3, "goals": 2, "rules": 3}
    assert operation_count > 50
    assert summary["expenses_by_category"]
    assert summary["income_total"] > 0
    assert len(exceeded_budgets) == 1
    assert currency_transfer.exchange_difference > Decimal("0")
    assert Goal.objects.filter(user=user, account__isnull=False).count() == 1


def test_second_run_recreates_the_same_data() -> None:
    seed_demo()
    first_rows = count_demo_rows(User.objects.get(username=DEMO_USERNAME))
    seed_demo()
    second_rows = count_demo_rows(User.objects.get(username=DEMO_USERNAME))

    assert second_rows == first_rows
    assert User.objects.filter(username=DEMO_USERNAME).count() == 1


def test_staff_user_is_never_overwritten() -> None:
    admin = User.objects.create_superuser("admin", password="lantern-orbit-58")

    with pytest.raises(CommandError):
        seed_demo(username="admin")

    assert User.objects.filter(id=admin.id).exists()
    assert not Account.objects.exists()


def test_weak_password_is_refused() -> None:
    with pytest.raises(CommandError):
        seed_demo(password="12345")

    assert not User.objects.filter(username=DEMO_USERNAME).exists()
