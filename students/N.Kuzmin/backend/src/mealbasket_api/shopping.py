from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from mealbasket_core import ShoppingResult, calculate_shopping
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .calculations import pantry_quantities
from .dependencies import CurrentUser, Db
from .models import ShoppingPurchase
from .schemas import PurchaseInput, RecordId, ShoppingItemRead, ShoppingRead, WeekStart
from .weeks import LoadedWeek, load_week, lock_week

router = APIRouter(prefix="/weeks/{week_start}/shopping", tags=["shopping"])


def shopping_result(
    db: Session, owner_id: int, week_start: date, week: LoadedWeek
) -> ShoppingResult:
    purchased: dict[int, Decimal] = {
        ingredient_id: quantity
        for ingredient_id, quantity in db.execute(
            select(ShoppingPurchase.ingredient_id, ShoppingPurchase.quantity).where(
                ShoppingPurchase.owner_id == owner_id,
                ShoppingPurchase.week_start == week_start,
            )
        )
    }
    return calculate_shopping(
        week.planned_recipes(), pantry_quantities(db, owner_id), purchased, week.budget
    )


def shopping_read(
    week_start: date, week: LoadedWeek, result: ShoppingResult
) -> ShoppingRead:
    return ShoppingRead(
        week_start=week_start,
        budget=week.budget,
        items=[ShoppingItemRead.model_validate(item) for item in result.items],
        estimated_total=result.estimated_total,
        remaining_total=result.remaining_total,
        unpriced_items=result.unpriced_items,
        over_budget=result.over_budget,
    )


@router.get("")
def get_shopping(week_start: WeekStart, db: Db, user: CurrentUser) -> ShoppingRead:
    week = load_week(db, user.id, week_start)
    return shopping_read(
        week_start, week, shopping_result(db, user.id, week_start, week)
    )


@router.put("/{ingredient_id}")
def put_purchase(
    week_start: WeekStart,
    ingredient_id: RecordId,
    payload: PurchaseInput,
    db: Db,
    user: CurrentUser,
) -> ShoppingRead:
    lock_week(db, user.id, week_start)
    week = load_week(db, user.id, week_start)
    item = next(
        (
            item
            for item in shopping_result(db, user.id, week_start, week).items
            if item.ingredient_id == ingredient_id
        ),
        None,
    )
    if item is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Ингредиента нет в списке покупок"
        )

    if payload.purchased:
        if item.to_buy <= 0:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Ингредиент есть дома"
            )
        db.execute(
            insert(ShoppingPurchase)
            .values(
                owner_id=user.id,
                week_start=week_start,
                ingredient_id=ingredient_id,
                quantity=item.to_buy,
            )
            .on_conflict_do_update(
                index_elements=[
                    ShoppingPurchase.owner_id,
                    ShoppingPurchase.week_start,
                    ShoppingPurchase.ingredient_id,
                ],
                set_={
                    "quantity": func.greatest(ShoppingPurchase.quantity, item.to_buy)
                },
            )
        )
    else:
        db.execute(
            delete(ShoppingPurchase).where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.week_start == week_start,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
        )
    response = shopping_read(
        week_start, week, shopping_result(db, user.id, week_start, week)
    )
    db.commit()
    return response
