from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from currencies.models import ExchangeRate
from ledger.models import Account, Category, DEFAULT_CURRENCY, MONEY_LIMIT, Operation, OperationKind, RecurringRule, Transfer
from users.models import User

ACCOUNT_NOT_FOUND_MESSAGE = "Счёт не найден"
ACCOUNT_ARCHIVED_MESSAGE = "Счёт в архиве"
ACCOUNT_CURRENCY_MISMATCH_MESSAGE = "Счёт можно сменить только на счёт в той же валюте"
CURRENCY_WITHOUT_RATE_MESSAGE = "Курса этой валюты ещё нет, поэтому счёт в ней пока не открыть"
CATEGORY_NOT_FOUND_MESSAGE = "Категория не найдена"
CATEGORY_KIND_MISMATCH_MESSAGE = "Вид категории не совпадает с видом операции"
CATEGORY_NAME_TAKEN_MESSAGE = "Категория с таким названием уже есть"
FUTURE_DATE_MESSAGE = "Дата не может быть позже сегодняшнего дня"
MISSING_RATE_MESSAGE = "Курса валюты счёта на эту дату нет"
TRANSFER_SAME_ACCOUNT_MESSAGE = "Счёт зачисления совпадает со счётом списания"
TRANSFER_AMOUNT_MISMATCH_MESSAGE = "При одной валюте сумма зачисления равна сумме списания"
TRANSFER_AMOUNT_IN_REQUIRED_MESSAGE = "Для перевода между валютами укажите, сколько зачислено"
TRANSFER_DIFFERENCE_TOO_LARGE_MESSAGE = "Курсовая разница вышла больше допустимой, проверьте обе суммы"

FieldErrors = list[tuple[str, str]]


class LedgerRuleError(Exception):
    def __init__(self, field_errors: FieldErrors) -> None:
        super().__init__(field_errors)
        self.field_errors = field_errors


class AccountInUseError(Exception):
    pass


class CategoryInUseError(Exception):
    pass


class CommonCategoryError(Exception):
    pass


class TransferOperationError(Exception):
    pass


def raise_if_errors(field_errors: FieldErrors) -> None:
    if field_errors:
        raise LedgerRuleError(field_errors)


def find_balance_rates(currencies: set[str], on_date: date) -> dict[str, ExchangeRate]:
    rates = ExchangeRate.objects.latest_by_currency(on_date).filter(currency__in=currencies)
    rates_by_currency = {rate.currency: rate for rate in rates}
    missing_currencies = currencies - set(rates_by_currency)

    # Курса с датой не позже «сегодня» нет, если счёт открыли по курсу нового дня, а потом сменили пояс на западный, где этот
    # день ещё не наступил. Тогда остаток пересчитывается по самому раннему курсу валюты, и его дата видна рядом с суммой
    if missing_currencies:
        earliest_rates = ExchangeRate.objects.filter(currency__in=missing_currencies).order_by("currency", "date").distinct("currency")
        rates_by_currency.update((rate.currency, rate) for rate in earliest_rates)

    return rates_by_currency


def attach_rub_balances(accounts: list[Account], on_date: date) -> list[Account]:
    # Остаток счёта в валюте пересчитывается в рубли по последнему курсу с датой не позже «сегодня» владельца, а дата курса
    # идёт рядом с суммой: курс на завтра, загруженный заранее, в остаток раньше срока не попадает.
    # Курсы всех валют берутся одним запросом, у рублёвых счетов запроса нет вовсе
    foreign_currencies = {account.currency for account in accounts if account.currency != DEFAULT_CURRENCY}
    latest_rates = {}

    if foreign_currencies:
        latest_rates = find_balance_rates(foreign_currencies, on_date)

    # Курс есть у каждого счёта в валюте: без курса такой счёт не открывается, а строки курсов не удаляются
    for account in accounts:
        rate = latest_rates.get(account.currency)
        account.balance_rub = account.balance if rate is None else rate.convert_to_rub(account.balance)
        account.rate_date = None if rate is None else rate.date

    return accounts


def sum_rub_balances(accounts: list[Account]) -> Decimal:
    balances = [account.balance_rub for account in accounts]

    return sum(balances, Decimal("0"))


def list_accounts_with_balances(user: User) -> list[Account]:
    accounts = list(Account.objects.for_user(user).with_balance().order_by("id"))

    return attach_rub_balances(accounts, user.get_today())


def read_account_with_balance(user: User, account_id: int) -> Account:
    account = Account.objects.for_user(user).with_balance().get(id=account_id)
    attach_rub_balances([account], user.get_today())

    return account


def has_rate_until(currency: str, last_date: date) -> bool:
    return ExchangeRate.objects.filter(currency=currency, date__lte=last_date).exists()


def create_account(user: User, name: str, kind: str, currency: str, initial_balance: Decimal) -> Account:
    # Счёт в валюте открывается, только если по ней уже есть курс: тогда остаток сразу пересчитывается в рубли, а операции
    # и правила с датой не раньше этого курса находят курс на свою дату
    is_foreign = currency != DEFAULT_CURRENCY

    if is_foreign and not has_rate_until(currency, user.get_today()):
        raise LedgerRuleError([("currency", CURRENCY_WITHOUT_RATE_MESSAGE)])

    account = Account.objects.create(user=user, name=name, kind=kind, currency=currency, initial_balance=initial_balance)

    return read_account_with_balance(user, account.id)


def update_account(user: User, account: Account, changes: dict[str, object]) -> Account:
    is_archiving = changes.get("is_archived") is True and not account.is_archived

    for field_name, value in changes.items():
        setattr(account, field_name, value)

    with transaction.atomic():
        if changes:
            account.save(update_fields=list(changes))

        # Архивный счёт новых операций не принимает, поэтому перенос в архив выключает его правила.
        # Возврат из архива правила обратно не включает: пропущенные даты начислять не нужно
        if is_archiving:
            RecurringRule.objects.filter(account=account, is_active=True).update(is_active=False)

    return read_account_with_balance(user, account.id)


def delete_account(account: Account) -> None:
    try:
        with transaction.atomic():
            account.delete()
    except IntegrityError as error:
        # RestrictedError наследует IntegrityError, и тот же перехват ловит ссылку, появившуюся между проверкой Django и удалением
        raise AccountInUseError from error


def is_category_name_taken(user: User, kind: str, name: str, excluded_category_id: int | None = None) -> bool:
    # Своя категория не повторяет ни свою, ни общую категорию того же вида
    same_name_categories = Category.objects.visible_to(user).filter(kind=kind, name=name)

    if excluded_category_id is not None:
        same_name_categories = same_name_categories.exclude(id=excluded_category_id)

    return same_name_categories.exists()


def create_category(user: User, name: str, kind: str) -> Category:
    if is_category_name_taken(user, kind, name):
        raise LedgerRuleError([("name", CATEGORY_NAME_TAKEN_MESSAGE)])

    try:
        with transaction.atomic():
            return Category.objects.create(user=user, name=name, kind=kind)
    except IntegrityError as error:
        # Название могли занять между проверкой и записью
        raise LedgerRuleError([("name", CATEGORY_NAME_TAKEN_MESSAGE)]) from error


def rename_category(user: User, category: Category, name: str | None) -> Category:
    if category.is_common:
        raise CommonCategoryError

    if name is None or name == category.name:
        return category

    if is_category_name_taken(user, category.kind, name, excluded_category_id=category.id):
        raise LedgerRuleError([("name", CATEGORY_NAME_TAKEN_MESSAGE)])

    category.name = name

    try:
        with transaction.atomic():
            category.save(update_fields=["name"])
    except IntegrityError as error:
        raise LedgerRuleError([("name", CATEGORY_NAME_TAKEN_MESSAGE)]) from error

    return category


def delete_category(category: Category) -> None:
    if category.is_common:
        raise CommonCategoryError

    try:
        with transaction.atomic():
            category.delete()
    except IntegrityError as error:
        raise CategoryInUseError from error


def find_own_account(user: User, account_id: int) -> Account | None:
    return Account.objects.for_user(user).filter(id=account_id).first()


def find_visible_category(user: User, category_id: int) -> Category | None:
    return Category.objects.visible_to(user).filter(id=category_id).first()


def check_selected_account(account: Account | None, field_name: str = "account_id") -> FieldErrors:
    if account is None:
        return [(field_name, ACCOUNT_NOT_FOUND_MESSAGE)]

    if account.is_archived:
        return [(field_name, ACCOUNT_ARCHIVED_MESSAGE)]

    return []


def check_selected_category(category: Category | None, operation_kind: str) -> FieldErrors:
    if category is None:
        return [("category_id", CATEGORY_NOT_FOUND_MESSAGE)]

    if category.kind != operation_kind:
        return [("category_id", CATEGORY_KIND_MISMATCH_MESSAGE)]

    return []


def check_operation_date(user: User, operation_date: date) -> FieldErrors:
    if operation_date > user.get_today():
        return [("date", FUTURE_DATE_MESSAGE)]

    return []


def find_fixed_rate(currency: str, operation_date: date) -> ExchangeRate | None:
    # Операция в валюте фиксирует последний курс с датой не позже своей даты: курс, установленный на субботу, действует
    # до понедельника. Рублёвая операция курса не имеет
    if currency == DEFAULT_CURRENCY:
        return None

    rate = ExchangeRate.objects.find_rate(currency, operation_date)

    if rate is None:
        raise LedgerRuleError([("date", MISSING_RATE_MESSAGE)])

    return rate


def check_account_change(user: User, operation: Operation, new_account_id: int) -> FieldErrors:
    new_account = find_own_account(user, new_account_id)
    account_errors = check_selected_account(new_account)

    if account_errors:
        return account_errors

    if new_account.currency != operation.account.currency:
        return [("account_id", ACCOUNT_CURRENCY_MISMATCH_MESSAGE)]

    return []


def recheck_references(user: User, account_id: int, category_id: int, operation_kind: str) -> FieldErrors:
    # Внешний ключ проверяется при фиксации транзакции: счёт или категорию могли удалить между проверкой и записью
    account_errors = check_selected_account(find_own_account(user, account_id))
    category_errors = check_selected_category(find_visible_category(user, category_id), operation_kind)

    return account_errors + category_errors


def create_operation(user: User, kind: str, account_id: int, category_id: int, amount: Decimal, operation_date: date, note: str) -> Operation:
    account = find_own_account(user, account_id)
    category = find_visible_category(user, category_id)
    field_errors = check_selected_account(account) + check_selected_category(category, kind) + check_operation_date(user, operation_date)
    raise_if_errors(field_errors)
    exchange_rate = find_fixed_rate(account.currency, operation_date)

    try:
        with transaction.atomic():
            # Владелец операции берётся из проверенного счёта: так он всегда совпадает с владельцем счёта
            return Operation.objects.create(
                user_id=account.user_id,
                account=account,
                category=category,
                kind=kind,
                amount=amount,
                date=operation_date,
                note=note,
                exchange_rate=exchange_rate,
            )
    except IntegrityError as error:
        reference_errors = recheck_references(user, account_id, category_id, kind)

        if reference_errors:
            raise LedgerRuleError(reference_errors) from error

        raise


def check_reference_changes(user: User, operation: Operation, new_account_id: int, new_category_id: int | None) -> FieldErrors:
    field_errors = []

    # Уже выбранный архивный счёт остаётся допустимым: проверяется только новый счёт
    if new_account_id != operation.account_id:
        field_errors.extend(check_account_change(user, operation, new_account_id))

    if new_category_id != operation.category_id:
        new_category = find_visible_category(user, new_category_id)
        field_errors.extend(check_selected_category(new_category, operation.kind))

    return field_errors


def update_operation(user: User, operation: Operation, changes: dict[str, object]) -> Operation:
    if operation.transfer_id is not None:
        raise TransferOperationError

    new_account_id = changes.get("account_id", operation.account_id)
    new_category_id = changes.get("category_id", operation.category_id)
    new_date = changes.get("date", operation.date)
    is_date_changed = new_date != operation.date
    field_errors = check_reference_changes(user, operation, new_account_id, new_category_id)

    if is_date_changed:
        field_errors.extend(check_operation_date(user, new_date))

    raise_if_errors(field_errors)
    update_fields = list(changes)

    # Курс фиксируется заново только при смене даты: счёт меняется лишь на счёт в той же валюте, и прежний курс ему подходит
    if is_date_changed:
        operation.exchange_rate = find_fixed_rate(operation.account.currency, new_date)
        update_fields.append("exchange_rate")

    for field_name, value in changes.items():
        setattr(operation, field_name, value)

    if not changes:
        return operation

    try:
        with transaction.atomic():
            operation.save(update_fields=update_fields)
    except IntegrityError as error:
        # Запись откатилась: операция перечитывается из базы, и проверяются те же изменённые ссылки, что и до записи
        operation.refresh_from_db()
        reference_errors = check_reference_changes(user, operation, new_account_id, new_category_id)

        if reference_errors:
            raise LedgerRuleError(reference_errors) from error

        raise

    return operation


def delete_operation(operation: Operation) -> None:
    if operation.transfer_id is not None:
        raise TransferOperationError

    operation.delete()


def lock_own_accounts(user: User, account_ids: set[int]) -> dict[int, Account]:
    # Строки блокируются по возрастанию id, поэтому два встречных перевода не ждут друг друга бесконечно.
    # Баланс здесь не считается: PostgreSQL не разрешает FOR UPDATE вместе с агрегатом
    locked_accounts = Account.objects.select_for_update().filter(user=user, id__in=account_ids).order_by("id")

    return {account.id: account for account in locked_accounts}


def check_transfer_accounts(from_account: Account | None, to_account: Account | None, is_same_account: bool) -> FieldErrors:
    field_errors = check_selected_account(from_account, "from_account_id")

    if is_same_account:
        field_errors.append(("to_account_id", TRANSFER_SAME_ACCOUNT_MESSAGE))

        return field_errors

    field_errors.extend(check_selected_account(to_account, "to_account_id"))

    return field_errors


def check_transfer_amounts(is_same_currency: bool, amount_out: Decimal, amount_in: Decimal | None) -> FieldErrors:
    # При одной валюте зачислено ровно столько, сколько списано. Между валютами сумму зачисления назначил банк, и её знает
    # только пользователь: правдоподобие сервер не проверяет, а опечатка видна по большой курсовой разнице
    if not is_same_currency and amount_in is None:
        return [("amount_in", TRANSFER_AMOUNT_IN_REQUIRED_MESSAGE)]

    if is_same_currency and amount_in is not None and amount_in != amount_out:
        return [("amount_in", TRANSFER_AMOUNT_MISMATCH_MESSAGE)]

    return []


def convert_with_rate(amount: Decimal, rate: ExchangeRate | None) -> Decimal:
    if rate is None:
        return amount

    return rate.convert_to_rub(amount)


def compute_exchange_difference(amount_out: Decimal, out_rate: ExchangeRate | None, amount_in: Decimal, in_rate: ExchangeRate | None) -> Decimal:
    # Курсовая разница — учётное тождество, а не проверка сумм: списанное в рублях минус зачисленное в рублях по курсам,
    # зафиксированным в двух операциях перевода. Больше нуля при потере на обмене, меньше нуля при выгоде
    rub_amount_out = convert_with_rate(amount_out, out_rate)
    rub_amount_in = convert_with_rate(amount_in, in_rate)

    return rub_amount_out - rub_amount_in


def create_transfer_operation(transfer: Transfer, account: Account, kind: str, amount: Decimal, exchange_rate: ExchangeRate | None) -> Operation:
    return Operation.objects.create(
        user_id=transfer.user_id,
        account=account,
        kind=kind,
        amount=amount,
        date=transfer.date,
        note=transfer.note,
        transfer=transfer,
        exchange_rate=exchange_rate,
    )


def transfer_money(
    user: User,
    from_account_id: int,
    to_account_id: int,
    amount_out: Decimal,
    amount_in: Decimal | None,
    transfer_date: date,
    note: str,
) -> Transfer:
    # Перевод и обе его операции пишутся одной транзакцией: сбой посередине не оставит половины перевода.
    # Блокировка держит проверенные счета до конца транзакции: их не перенесут в архив и не удалят, пока перевод не записан
    with transaction.atomic():
        accounts_by_id = lock_own_accounts(user, {from_account_id, to_account_id})
        from_account = accounts_by_id.get(from_account_id)
        to_account = accounts_by_id.get(to_account_id)
        is_same_account = from_account_id == to_account_id
        field_errors = check_transfer_accounts(from_account, to_account, is_same_account)

        # Суммы сверяются только у проверенных счетов: валюту ненайденного счёта сравнить не с чем
        if not field_errors:
            is_same_currency = from_account.currency == to_account.currency
            field_errors.extend(check_transfer_amounts(is_same_currency, amount_out, amount_in))

        field_errors.extend(check_operation_date(user, transfer_date))
        raise_if_errors(field_errors)

        received_amount = amount_out if amount_in is None else amount_in
        out_rate = find_fixed_rate(from_account.currency, transfer_date)
        in_rate = find_fixed_rate(to_account.currency, transfer_date)
        exchange_difference = compute_exchange_difference(amount_out, out_rate, received_amount, in_rate)

        # Каждая сумма укладывается в двенадцать цифр в своей валюте, а разница в рублях может выйти больше и не поместиться
        # в поле перевода. Такой перевод отклоняется ошибкой у суммы зачисления, а не ошибкой базы
        if abs(exchange_difference) >= MONEY_LIMIT:
            raise LedgerRuleError([("amount_in", TRANSFER_DIFFERENCE_TOO_LARGE_MESSAGE)])

        # Владелец берётся из проверенного счёта
        transfer = Transfer.objects.create(
            user_id=from_account.user_id,
            from_account=from_account,
            to_account=to_account,
            amount_out=amount_out,
            amount_in=received_amount,
            exchange_difference=exchange_difference,
            date=transfer_date,
            note=note,
        )

        create_transfer_operation(transfer, from_account, OperationKind.TRANSFER_OUT, amount_out, out_rate)
        create_transfer_operation(transfer, to_account, OperationKind.TRANSFER_IN, received_amount, in_rate)

    return transfer
