from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
import random

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.db.models import Sum

from currencies.cbr_client import parse_rate_history
from currencies.services import save_rates
from ledger import services as ledger_services
from ledger.models import Account, build_rub_amount, Category, Operation
from planning import services as planning_services
from planning.months import first_day_of_month, next_month_start
from recurring import services as recurring_services
from users.models import User
from users.services import register_user, UserRuleError

DEMO_DATA_FOLDER = Path(__file__).resolve().parents[2] / "demo_data"
USD_HISTORY_FILE = DEMO_DATA_FOLDER / "usd_rates_2026-09-01_2026-12-06.xml"
USD_CURRENCY_ID = "R01235"
DEFAULT_TIME_ZONE = "Asia/Yekaterinburg"
# Одно и то же зерно даёт одни и те же суммы: показ на защите не зависит от случая
RANDOM_SEED = 2026
EARLIER_MONTH_COUNT = 2
GROCERY_DAYS = 3
WEEK_DAYS = 7
CENT = Decimal("0.01")
HUNDRED = Decimal("100")
# Лимит продуктов ставится ниже уже потраченного: на сводке и странице бюджетов виден один превышенный бюджет
EXCEEDED_LIMIT_SHARE = Decimal("0.8")
COMFORTABLE_LIMIT_SHARE = Decimal("1.5")
MINIMUM_LIMIT = Decimal("1000.00")
# Банк меняет доллары дороже курса Банка России: разница попадает в перевод как курсовая
BANK_MARGIN = Decimal("1.02")


@dataclass(frozen=True)
class MonthlyPayment:
    category_name: str
    kind: str
    day: int
    amount: str
    note: str


MONTHLY_PAYMENTS = (
    MonthlyPayment("Зарплата", "income", 5, "120000.00", "Зарплата"),
    MonthlyPayment("Жильё", "expense", 10, "35000.00", "Аренда квартиры"),
    MonthlyPayment("Связь", "expense", 15, "650.00", "Мобильная связь и интернет"),
    MonthlyPayment("Подписки", "expense", 20, "399.00", "Музыка"),
    MonthlyPayment("Спорт", "expense", 2, "3500.00", "Абонемент в бассейн"),
)


class Command(BaseCommand):
    help = "Создаёт демонстрационного пользователя с данными за три месяца, а с --replace пересоздаёт его данные"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--username", required=True, help="Логин демонстрационного пользователя")
        parser.add_argument("--password", required=True, help="Пароль, проверяется валидаторами Django")
        parser.add_argument("--time-zone", default=DEFAULT_TIME_ZONE, help="Часовой пояс пользователя")

        parser.add_argument(
            "--replace",
            action="store_true",
            help="Удалить пользователя с этим логином вместе со всеми его данными и создать заново",
        )

    def handle(self, *args: object, **options: object) -> None:
        # Логин приводится к тому же виду, что и при регистрации: иначе повторный запуск не нашёл бы созданного пользователя
        username = User.normalize_username(options["username"])
        existing_user = User.objects.filter(username=username).first()

        # Команда стирает данные пользователя, поэтому сотрудника с доступом к админке она не трогает
        if existing_user is not None and (existing_user.is_staff or existing_user.is_superuser):
            raise CommandError(f"Пользователь {username} входит в админку, поэтому демонстрационные данные для него не создаются")

        # Без явного согласия чужие данные не удаляются: логин мог совпасть с настоящим пользователем
        if existing_user is not None and not options["replace"]:
            raise CommandError(f"Пользователь {username} уже есть. Чтобы удалить его данные и создать заново, добавьте --replace")

        with transaction.atomic():
            if existing_user is not None:
                existing_user.delete()

            try:
                user = register_user(username, options["password"], options["time_zone"])
            except UserRuleError as error:
                messages = ". ".join(message for _field_name, message in error.field_errors)

                raise CommandError(messages) from error

            summary = DemoSeeder(user).seed()

        self.stdout.write(summary)


class DemoSeeder:
    def __init__(self, user: User) -> None:
        self.user = user
        self.today = user.get_today()
        self.first_day = self.shift_months(first_day_of_month(self.today), -EARLIER_MONTH_COUNT)
        self.random = random.Random(RANDOM_SEED)
        self.operation_count = 0

    @staticmethod
    def shift_months(month_start: date, month_count: int) -> date:
        shifted_month = month_start

        for _ in range(abs(month_count)):
            if month_count > 0:
                shifted_month = next_month_start(shifted_month)
            else:
                shifted_month = first_day_of_month(shifted_month - timedelta(days=1))

        return shifted_month

    def find_category(self, name: str, kind: str) -> Category:
        return Category.objects.visible_to(self.user).get(name=name, kind=kind)

    def pick_amount(self, low: int, high: int) -> Decimal:
        whole_rubles = self.random.randint(low, high)
        kopecks = self.random.choice((0, 0, 50, 90))

        return Decimal(whole_rubles) + Decimal(kopecks) / HUNDRED

    def add_operation(self, account: Account, category: Category, amount: Decimal, operation_date: date, note: str = "") -> None:
        ledger_services.create_operation(self.user, category.kind, account.id, category.id, amount, operation_date, note)
        self.operation_count += 1

    def load_dollar_rates(self) -> None:
        history = parse_rate_history(USD_HISTORY_FILE.read_bytes(), "USD", USD_CURRENCY_ID)
        save_rates(history)

    def create_accounts(self) -> dict[str, Account]:
        accounts = {
            "card": ledger_services.create_account(self.user, "Зарплатная карта", "card", "RUB", Decimal("45000.00")),
            "cash": ledger_services.create_account(self.user, "Наличные", "cash", "RUB", Decimal("15000.00")),
            "savings": ledger_services.create_account(self.user, "Накопительный счёт", "savings", "RUB", Decimal("100000.00")),
            "dollars": ledger_services.create_account(self.user, "Доллары", "cash", "USD", Decimal("300.00")),
        }

        return accounts

    def create_own_categories(self) -> None:
        ledger_services.create_category(self.user, "Спорт", "expense")
        ledger_services.create_category(self.user, "Фриланс", "income")

    def add_monthly_payments(self, card_account: Account) -> None:
        month_start = self.first_day

        while month_start <= self.today:
            for payment in MONTHLY_PAYMENTS:
                payment_date = month_start.replace(day=payment.day)

                if payment_date <= self.today:
                    category = self.find_category(payment.category_name, payment.kind)
                    self.add_operation(card_account, category, Decimal(payment.amount), payment_date, payment.note)

            month_start = next_month_start(month_start)

    def add_daily_expenses(self, accounts: dict[str, Account]) -> None:
        groceries = self.find_category("Продукты", "expense")
        cafe = self.find_category("Кафе", "expense")
        transport = self.find_category("Транспорт", "expense")
        entertainment = self.find_category("Развлечения", "expense")
        day = self.first_day
        day_number = 0

        # Продукты раз в три дня, кафе, транспорт и развлечения раз в неделю, в разные дни недели
        while day <= self.today:
            if day_number % GROCERY_DAYS == 0:
                self.add_operation(accounts["card"], groceries, self.pick_amount(1200, 4500), day)

            if day_number % WEEK_DAYS == 1:
                self.add_operation(accounts["card"], cafe, self.pick_amount(600, 2500), day)

            if day_number % WEEK_DAYS == 3:
                self.add_operation(accounts["cash"], transport, self.pick_amount(300, 1200), day, "Такси и метро")

            if day_number % WEEK_DAYS == 5:
                self.add_operation(accounts["card"], entertainment, self.pick_amount(1500, 5000), day)

            day += timedelta(days=1)
            day_number += 1

    def add_dollar_expenses(self, dollar_account: Account) -> None:
        subscriptions = self.find_category("Подписки", "expense")
        freelance = self.find_category("Фриланс", "income")
        month_start = self.first_day

        while month_start <= self.today:
            subscription_date = month_start.replace(day=25)
            freelance_date = month_start.replace(day=12)

            if freelance_date <= self.today:
                self.add_operation(dollar_account, freelance, self.pick_amount(150, 300), freelance_date, "Заказ на перевод текста")

            if subscription_date <= self.today:
                self.add_operation(dollar_account, subscriptions, Decimal("9.99"), subscription_date, "Облачное хранилище")

            month_start = next_month_start(month_start)

    def add_transfers(self, accounts: dict[str, Account]) -> None:
        previous_month = self.shift_months(first_day_of_month(self.today), -1)
        savings_date = previous_month.replace(day=6)
        exchange_date = previous_month.replace(day=16)
        ledger_services.transfer_money(self.user, accounts["card"].id, accounts["savings"].id, Decimal("20000.00"), None, savings_date, "В копилку")

        # Сумма зачисления меньше, чем по курсу Банка России: банк взял свою наценку, и в переводе видна курсовая разница
        rate = ledger_services.find_fixed_rate("USD", exchange_date)
        roubles_out = Decimal("10000.00")
        dollars_in = (roubles_out * rate.nominal / rate.value / BANK_MARGIN).quantize(CENT, rounding=ROUND_DOWN)
        card_id = accounts["card"].id
        dollars_id = accounts["dollars"].id
        ledger_services.transfer_money(self.user, card_id, dollars_id, roubles_out, dollars_in, exchange_date, "Покупка долларов")

    def sum_month_expenses(self, category: Category, month_start: date) -> Decimal:
        # Лимит считается от рублёвых эквивалентов, как потраченное в самом бюджете
        month_end = next_month_start(month_start)
        month_expenses = Operation.objects.for_user(self.user).filter(category=category, date__gte=month_start, date__lt=month_end)
        rub_sum = Sum(build_rub_amount())

        return month_expenses.aggregate(total=rub_sum)["total"] or Decimal("0")

    def round_limit(self, amount: Decimal) -> Decimal:
        rounded_amount = (amount / HUNDRED).quantize(Decimal("1"), rounding=ROUND_DOWN) * HUNDRED

        return max(rounded_amount, MINIMUM_LIMIT)

    def create_budgets(self, card_account: Account) -> None:
        month_start = first_day_of_month(self.today)
        groceries = self.find_category("Продукты", "expense")

        # В первые дни месяца продуктов может ещё не быть: тогда сегодняшняя покупка делает превышение видимым
        if self.sum_month_expenses(groceries, month_start) == 0:
            self.add_operation(card_account, groceries, Decimal("3200.00"), self.today)

        groceries_spent = self.sum_month_expenses(groceries, month_start)
        planning_services.create_budget(self.user, groceries.id, month_start, self.round_limit(groceries_spent * EXCEEDED_LIMIT_SHARE))

        for category_name in ("Кафе", "Транспорт"):
            category = self.find_category(category_name, "expense")
            spent = self.sum_month_expenses(category, month_start)
            planning_services.create_budget(self.user, category.id, month_start, self.round_limit(spent * COMFORTABLE_LIMIT_SHARE + MINIMUM_LIMIT))

    def create_goals(self, savings_account: Account) -> None:
        month_start = first_day_of_month(self.today)
        vacation_deadline = self.shift_months(month_start, 7)
        laptop_deadline = self.shift_months(month_start, 4)
        planning_services.create_goal(self.user, "Отпуск на море", Decimal("250000.00"), vacation_deadline, savings_account.id, Decimal("0"))
        planning_services.create_goal(self.user, "Новый ноутбук", Decimal("90000.00"), laptop_deadline, None, Decimal("25000.00"))

    def create_rules(self, card_account: Account) -> None:
        # Правила начинаются завтра: прошлые месяцы уже записаны операциями, а задним числом правило не начисляет
        tomorrow = self.today + timedelta(days=1)
        salary = self.find_category("Зарплата", "income")
        housing = self.find_category("Жильё", "expense")
        subscriptions = self.find_category("Подписки", "expense")
        card_id = card_account.id
        recurring_services.create_rule(self.user, "Зарплата", card_id, salary.id, Decimal("120000.00"), "monthly", 5, tomorrow, None)
        recurring_services.create_rule(self.user, "Аренда квартиры", card_id, housing.id, Decimal("35000.00"), "monthly", 10, tomorrow, None)
        recurring_services.create_rule(self.user, "Музыка", card_id, subscriptions.id, Decimal("399.00"), "monthly", 20, tomorrow, None)

    def seed(self) -> str:
        self.load_dollar_rates()
        accounts = self.create_accounts()
        self.create_own_categories()
        self.add_monthly_payments(accounts["card"])
        self.add_daily_expenses(accounts)
        self.add_dollar_expenses(accounts["dollars"])
        self.add_transfers(accounts)
        self.create_budgets(accounts["card"])
        self.create_goals(accounts["savings"])
        self.create_rules(accounts["card"])

        return f"Пользователь {self.user.username}: 4 счёта, операций {self.operation_count}, 2 перевода, 3 бюджета, 2 цели, 3 правила"
