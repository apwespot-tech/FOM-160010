from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from hypothesis import given, settings, strategies
from hypothesis.extra.django import TestCase

from ledger import services
from ledger.models import Account, Category, DECREASING_OPERATION_KINDS, INCREASING_OPERATION_KINDS, Operation, Transfer
from ledger.tests.factories import make_account
from users.models import User

ACCOUNT_COUNT = 3
INITIAL_BALANCE = Decimal("1000.00")
OPERATION_DATE = date(2026, 11, 18)
EXAMPLE_COUNT = 100
MAX_STEP_COUNT = 10
STEP_KINDS = ("income", "expense", "transfer")
MIN_AMOUNT = Decimal("0.01")
MAX_AMOUNT = Decimal("99999.99")


@dataclass(frozen=True)
class LedgerStep:
    kind: str
    account_index: int
    target_index: int
    amount: Decimal


@strategies.composite
def ledger_steps(draw: strategies.DrawFn) -> LedgerStep:
    kind = draw(strategies.sampled_from(STEP_KINDS))
    account_index = draw(strategies.integers(min_value=0, max_value=ACCOUNT_COUNT - 1))
    amount = draw(strategies.decimals(min_value=MIN_AMOUNT, max_value=MAX_AMOUNT, places=2))
    # Счёт зачисления всегда другой: перевод на тот же счёт сервис отклоняет, это проверяет тест маршрутов
    target_offset = draw(strategies.integers(min_value=1, max_value=ACCOUNT_COUNT - 1))
    target_index = (account_index + target_offset) % ACCOUNT_COUNT

    return LedgerStep(kind=kind, account_index=account_index, target_index=target_index, amount=amount)


LEDGER_STEP_LISTS = strategies.lists(ledger_steps(), min_size=1, max_size=MAX_STEP_COUNT)


def sum_amounts(account: Account, kinds: list[str]) -> Decimal:
    total = Operation.objects.filter(account=account, kind__in=kinds).aggregate(total=Sum("amount"))["total"]

    return total or Decimal("0")


class TestLedgerInvariants(TestCase):
    # Тест наследует TestCase из Hypothesis: он откатывает базу после каждого примера, а не один раз на весь тест
    def setUp(self) -> None:
        self.salary = Category.objects.get(user=None, kind="income", name="Зарплата")
        self.groceries = Category.objects.get(user=None, kind="expense", name="Продукты")

    def apply_step(self, user: User, accounts: list[Account], step: LedgerStep) -> Decimal:
        account = accounts[step.account_index]

        if step.kind == "transfer":
            target_account = accounts[step.target_index]
            services.transfer_money(user, account.id, target_account.id, step.amount, None, OPERATION_DATE, "")

            return Decimal("0")

        category = self.salary if step.kind == "income" else self.groceries
        services.create_operation(user, step.kind, account.id, category.id, step.amount, OPERATION_DATE, "")

        if step.kind == "income":
            return step.amount

        return -step.amount

    def assert_balances_match_operations(self, user: User) -> None:
        for account in Account.objects.for_user(user).with_balance():
            incoming = sum_amounts(account, INCREASING_OPERATION_KINDS)
            outgoing = sum_amounts(account, DECREASING_OPERATION_KINDS)

            self.assertEqual(account.balance, account.initial_balance + incoming - outgoing)

    def assert_transfers_are_whole(self, user: User) -> None:
        for transfer in Transfer.objects.for_user(user).prefetch_related("operations"):
            operations = {operation.kind: operation for operation in transfer.operations.all()}

            self.assertEqual(set(operations), {"transfer_out", "transfer_in"})
            self.assertEqual(operations["transfer_out"].account_id, transfer.from_account_id)
            self.assertEqual(operations["transfer_in"].account_id, transfer.to_account_id)
            self.assertEqual(operations["transfer_out"].amount, operations["transfer_in"].amount)

    @settings(max_examples=EXAMPLE_COUNT, deadline=None)
    @given(steps=LEDGER_STEP_LISTS)
    def test_balances_follow_operations(self, steps: list[LedgerStep]) -> None:
        user = User.objects.create_user("anna", time_zone="Asia/Yekaterinburg")
        accounts = [make_account(user, name=f"Счёт {index}", initial_balance=str(INITIAL_BALANCE)) for index in range(ACCOUNT_COUNT)]
        expected_total = INITIAL_BALANCE * ACCOUNT_COUNT

        for step in steps:
            expected_total += self.apply_step(user, accounts, step)
            balances = [account.balance for account in Account.objects.for_user(user).with_balance()]

            self.assert_balances_match_operations(user)
            self.assert_transfers_are_whole(user)
            # Общая сумма меняется только на доходы и расходы, переводы её не трогают
            balance_total = sum(balances, Decimal("0"))
            self.assertEqual(balance_total, expected_total)

        foreign_owner_count = Operation.objects.filter(user=user).exclude(account__user=user).count()

        self.assertEqual(foreign_owner_count, 0)
