from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from mealbasket_core import ShoppingResult, calculate_shopping
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .calculations import pantry_quantities
from .dependencies import CurrentUser, Db
from .models import PantryStock, ShoppingPurchase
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
    pantry = pantry_quantities(db, owner_id)
    # Reconstruct the stock before this week's cooked meals. Those meals remain
    # in the plan, so their consumption must be included exactly once.
    for entry in week.entries:
        for ingredient_id, amount in (entry.consumed or {}).items():
            key = int(ingredient_id)
            pantry[key] = pantry.get(key, Decimal(0)) + Decimal(amount)
    # Quantities checked off for this week have already been added to the pantry.
    # Subtract them here so they remain visible as purchased for the active plan.
    available_pantry = {
        ingredient_id: max(
            quantity - purchased.get(ingredient_id, Decimal(0)), Decimal(0)
        )
        for ingredient_id, quantity in pantry.items()
    }
    return calculate_shopping(
        week.planned_recipes(), available_pantry, purchased, week.budget
    )


def shopping_read(
    week_start: date, week: LoadedWeek, result: ShoppingResult
) -> ShoppingRead:
    return ShoppingRead(
        week_start=week_start,
        budget=week.budget,
        items=[ShoppingItemRead.model_validate(item) for item in result.items],
        estimated_total=result.estimated_total,
        package_total=result.package_total,
        purchased_total=result.purchased_total,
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
        if item.remaining <= 0:
            return shopping_read(
                week_start, week, shopping_result(db, user.id, week_start, week)
            )
        if item.to_buy <= 0:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Ингредиент есть дома"
            )
        purchase = db.scalar(
            select(ShoppingPurchase)
            .where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.week_start == week_start,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
            .with_for_update()
        )
        previous_quantity = purchase.quantity if purchase is not None else Decimal(0)
        stocked_quantity = (
            purchase.stocked_quantity if purchase is not None else Decimal(0)
        )
        target_quantity = max(item.package_quantity, previous_quantity)
        additional_quantity = max(Decimal(0), target_quantity - stocked_quantity)
        db.execute(
            insert(ShoppingPurchase)
            .values(
                owner_id=user.id,
                week_start=week_start,
                ingredient_id=ingredient_id,
                quantity=target_quantity,
                stocked_quantity=target_quantity,
            )
            .on_conflict_do_update(
                index_elements=[
                    ShoppingPurchase.owner_id,
                    ShoppingPurchase.week_start,
                    ShoppingPurchase.ingredient_id,
                ],
                set_={
                    "quantity": func.greatest(
                        ShoppingPurchase.quantity, target_quantity
                    ),
                    "stocked_quantity": func.greatest(
                        ShoppingPurchase.stocked_quantity, target_quantity
                    ),
                },
            )
        )
        if additional_quantity > 0:
            db.execute(
                insert(PantryStock)
                .values(
                    owner_id=user.id,
                    ingredient_id=ingredient_id,
                    quantity=additional_quantity,
                )
                .on_conflict_do_update(
                    index_elements=[PantryStock.owner_id, PantryStock.ingredient_id],
                    set_={"quantity": PantryStock.quantity + additional_quantity},
                )
            )
    else:
        if any(str(ingredient_id) in (entry.consumed or {}) for entry in week.entries):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Сначала отмените приготовление блюда с этим ингредиентом.",
            )
        purchase = db.scalar(
            select(ShoppingPurchase)
            .where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.week_start == week_start,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
            .with_for_update()
        )
        stocked_quantity = (
            purchase.stocked_quantity if purchase is not None else Decimal(0)
        )
        db.execute(
            delete(ShoppingPurchase).where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.week_start == week_start,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
        )
        if stocked_quantity > 0:
            stock = db.scalar(
                select(PantryStock)
                .where(
                    PantryStock.owner_id == user.id,
                    PantryStock.ingredient_id == ingredient_id,
                )
                .with_for_update()
            )
            if stock is not None:
                stock.quantity -= min(stock.quantity, stocked_quantity)
                if stock.quantity <= 0:
                    db.delete(stock)
    response = shopping_read(
        week_start, week, shopping_result(db, user.id, week_start, week)
    )
    db.commit()
    return response
