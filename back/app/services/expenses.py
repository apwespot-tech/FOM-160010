from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import bad_request, conflict, not_found
from app.models import (
    MANUAL_EXPENSE_CATEGORIES,
    Car,
    Expense,
    ExpenseCategory,
    User,
)
from app.schemas.expense import ExpenseOut, ManualExpenseCreate, ManualExpenseUpdate
from app.services.cars import get_owned_car


def _to_expense_out(expense: Expense) -> ExpenseOut:
    if expense.fuel_entry_id is not None:
        source_type = "fuel"
        source_id = expense.fuel_entry_id
    elif expense.maintenance_record_id is not None:
        source_type = "maintenance"
        source_id = expense.maintenance_record_id
    else:
        source_type = "manual"
        source_id = None
    return ExpenseOut(
        id=expense.id,
        car_id=expense.car_id,
        expense_date=expense.expense_date,
        category=expense.category,
        amount=float(expense.amount),
        note=expense.note,
        source_type=source_type,
        source_id=source_id,
        is_editable=source_type == "manual",
        created_at=expense.created_at,
    )


def _check_manual_category(category: ExpenseCategory) -> None:
    if category not in MANUAL_EXPENSE_CATEGORIES:
        raise bad_request(
            "manual_category_forbidden",
            "Топливо и ТО добавляются через соответствующие разделы, чтобы избежать двойного учёта",
            {"allowed": [c.value for c in MANUAL_EXPENSE_CATEGORIES]},
        )


async def get_owned_expense(
    session: AsyncSession, expense_id: int, user_id: int
) -> Expense:
    expense = (
        await session.execute(
            select(Expense)
            .join(Car, Expense.car_id == Car.id)
            .where(Expense.id == expense_id, Car.user_id == user_id)
        )
    ).scalar_one_or_none()
    if expense is None:
        raise not_found("Запись расхода")
    return expense


async def list_expenses(
    session: AsyncSession,
    user_id: int,
    car_id: int | None = None,
    category: ExpenseCategory | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[ExpenseOut]:
    if from_date is not None and to_date is not None and from_date > to_date:
        raise bad_request(
            "invalid_date_range", "Начало периода не может быть позже окончания"
        )
    query = (
        select(Expense)
        .join(Car, Expense.car_id == Car.id)
        .where(Car.user_id == user_id)
    )
    if car_id is not None:
        query = query.where(Expense.car_id == car_id)
    if category is not None:
        query = query.where(Expense.category == category)
    if from_date is not None:
        query = query.where(Expense.expense_date >= from_date)
    if to_date is not None:
        query = query.where(Expense.expense_date <= to_date)
    query = query.order_by(Expense.expense_date.desc(), Expense.id.desc())
    expenses = (await session.execute(query)).scalars().all()
    return [_to_expense_out(e) for e in expenses]


async def create_expense(
    session: AsyncSession, user: User, payload: ManualExpenseCreate
) -> ExpenseOut:
    car = await get_owned_car(session, payload.car_id, user.id)
    _check_manual_category(payload.category)
    if payload.expense_date > date.today():
        raise bad_request("expense_future_date", "Дата расхода не может быть в будущем")
    expense = Expense(
        car_id=car.id,
        expense_date=payload.expense_date,
        category=payload.category,
        amount=payload.amount,
        note=payload.note,
    )
    session.add(expense)
    await session.commit()
    await session.refresh(expense)
    return _to_expense_out(expense)


async def update_expense(
    session: AsyncSession, expense_id: int, user_id: int, payload: ManualExpenseUpdate
) -> ExpenseOut:
    expense = await get_owned_expense(session, expense_id, user_id)
    if expense.fuel_entry_id is not None or expense.maintenance_record_id is not None:
        raise conflict(
            "expense_derived",
            "Этот расход создан заправкой или записью ТО. Измените исходную запись.",
        )
    data = payload.model_dump(exclude_unset=True)
    for field in ("expense_date", "category", "amount"):
        if field in data and data[field] is None:
            raise bad_request("expense_required_field", "Обязательное поле не может быть пустым")
    if "category" in data:
        _check_manual_category(data["category"])
    if "expense_date" in data and data["expense_date"] > date.today():
        raise bad_request("expense_future_date", "Дата расхода не может быть в будущем")
    for field, value in data.items():
        setattr(expense, field, value)
    await session.commit()
    await session.refresh(expense)
    return _to_expense_out(expense)


async def delete_expense(session: AsyncSession, expense_id: int, user_id: int) -> None:
    expense = await get_owned_expense(session, expense_id, user_id)
    if expense.fuel_entry_id is not None or expense.maintenance_record_id is not None:
        raise conflict(
            "expense_derived",
            "Этот расход создан заправкой или записью ТО. Удалите исходную запись.",
        )
    await session.delete(expense)
    await session.commit()
