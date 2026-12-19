from datetime import date

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.models import ExpenseCategory
from app.schemas.expense import ExpenseOut, ManualExpenseCreate, ManualExpenseUpdate
from app.services import expenses as expense_service

router = APIRouter(prefix="/expenses", tags=["expenses"])


@router.get("", response_model=list[ExpenseOut])
async def list_expenses(
    session: DbSession,
    user: CurrentUser,
    car_id: int | None = Query(default=None),
    category: ExpenseCategory | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
) -> list[ExpenseOut]:
    return await expense_service.list_expenses(
        session,
        user.id,
        car_id=car_id,
        category=category,
        from_date=from_date,
        to_date=to_date,
    )


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ManualExpenseCreate, session: DbSession, user: CurrentUser
) -> ExpenseOut:
    return await expense_service.create_expense(session, user, payload)


@router.patch("/{expense_id}", response_model=ExpenseOut)
async def update_expense(
    expense_id: int,
    payload: ManualExpenseUpdate,
    session: DbSession,
    user: CurrentUser,
) -> ExpenseOut:
    return await expense_service.update_expense(session, expense_id, user.id, payload)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: int, session: DbSession, user: CurrentUser
) -> Response:
    await expense_service.delete_expense(session, expense_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
