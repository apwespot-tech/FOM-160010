from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Response, status
from mealbasket_core import PurchaseSummary, calculate_shopping
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .calculations import ingredient_spec, pantry_quantities
from .catalog import lock_ingredient
from .dependencies import CurrentUser, Db
from .models import CustomShoppingItem, Ingredient, PantryStock, ShoppingPurchase
from .schemas import (
    CustomItemInput,
    CustomItemRead,
    CustomItemUpdate,
    PurchaseInput,
    RecordId,
    ShoppingItemRead,
    ShoppingRead,
    WeekStart,
)
from .weeks import LoadedWeek, load_week, lock_week

router = APIRouter(prefix="/weeks/{week_start}/shopping", tags=["shopping"])


def shopping_inputs(
    db: Session, owner_id: int, week_start: date, week: LoadedWeek
) -> tuple[dict[int, Decimal], dict[int, PurchaseSummary]]:
    """Use the same stock, consumption and paid amounts for preview and checkout."""
    pantry = pantry_quantities(db, owner_id)
    # Cooked meals are still in the plan. Credit precisely what they used.
    for key, amount in week.consumed_quantities().items():
        pantry[key] = pantry.get(key, Decimal(0)) + amount

    batch = ShoppingPurchase
    count = func.ceil(batch.quantity / batch.package_size)
    rows = db.execute(
        select(
            Ingredient,
            func.sum(batch.quantity),
            func.sum(batch.stocked_quantity),
            func.sum(count),
            func.sum(count * batch.package_price),
            func.bool_or(batch.package_price.is_(None)),
        )
        .join(
            batch,
            (batch.ingredient_id == Ingredient.id)
            & (batch.owner_id == Ingredient.owner_id),
        )
        .where(batch.owner_id == owner_id, batch.week_start == week_start)
        .group_by(Ingredient.id)
    )
    purchases: dict[int, PurchaseSummary] = {}
    for ingredient, quantity, transferred, packages, paid, unpriced in rows:
        key = ingredient.id
        # A stock correction can leave less on hand than was paid for.
        stock = pantry.get(key, Decimal(0))
        available = min(stock, transferred)
        pantry[key] = stock - available
        purchases[key] = PurchaseSummary(
            ingredient_spec(ingredient),
            quantity,
            available,
            int(packages),
            paid,
            unpriced,
        )
    return pantry, purchases


def shopping_read(
    db: Session, owner_id: int, week_start: date, week: LoadedWeek
) -> ShoppingRead:
    pantry, purchases = shopping_inputs(db, owner_id, week_start, week)
    result = calculate_shopping(week.planned_recipes(), pantry, purchases, week.budget)
    custom_items = db.scalars(
        select(CustomShoppingItem)
        .where(
            CustomShoppingItem.owner_id == owner_id,
            CustomShoppingItem.week_start == week_start,
        )
        .order_by(CustomShoppingItem.id)
    )
    return ShoppingRead(
        week_start=week_start,
        budget=week.budget,
        items=[ShoppingItemRead.model_validate(item) for item in result.items],
        custom_items=[CustomItemRead.model_validate(item) for item in custom_items],
        estimated_total=result.estimated_total,
        package_total=result.package_total,
        purchased_total=result.purchased_total,
        remaining_total=result.remaining_total,
        weekly_total=result.weekly_total,
        unpriced_items=result.unpriced_items,
        over_budget=result.over_budget,
    )


@router.get("")
def get_shopping(week_start: WeekStart, db: Db, user: CurrentUser) -> ShoppingRead:
    return shopping_read(db, user.id, week_start, load_week(db, user.id, week_start))


@router.post("/custom-items", status_code=status.HTTP_201_CREATED)
def add_custom_item(
    week_start: WeekStart, payload: CustomItemInput, db: Db, user: CurrentUser
) -> CustomItemRead:
    lock_week(db, user.id, week_start)
    item = CustomShoppingItem(
        owner_id=user.id, week_start=week_start, name=payload.name
    )
    db.add(item)
    db.commit()
    return CustomItemRead.model_validate(item)


def owned_custom_item(
    db: Session, owner_id: int, week_start: date, item_id: int
) -> CustomShoppingItem:
    item = db.scalar(
        select(CustomShoppingItem)
        .where(
            CustomShoppingItem.owner_id == owner_id,
            CustomShoppingItem.week_start == week_start,
            CustomShoppingItem.id == item_id,
        )
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Позиция не найдена")
    return item


@router.patch("/custom-items/{item_id}")
def update_custom_item(
    week_start: WeekStart,
    item_id: RecordId,
    payload: CustomItemUpdate,
    db: Db,
    user: CurrentUser,
) -> CustomItemRead:
    item = owned_custom_item(db, user.id, week_start, item_id)
    item.checked = payload.checked
    db.commit()
    return CustomItemRead.model_validate(item)


@router.delete("/custom-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_custom_item(
    week_start: WeekStart, item_id: RecordId, db: Db, user: CurrentUser
) -> Response:
    db.delete(owned_custom_item(db, user.id, week_start, item_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    ingredient = lock_ingredient(db, user.id, ingredient_id)
    current = shopping_read(db, user.id, week_start, week)
    item = next(
        (row for row in current.items if row.ingredient_id == ingredient_id), None
    )
    if item is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Ингредиента нет в списке покупок"
        )

    if payload.purchased:
        if not item.remaining_package_count:
            return current
        # Buy only the outstanding packages at today's size and price.
        amount = item.remaining_package_count * ingredient.price_quantity
        db.add(
            ShoppingPurchase(
                owner_id=user.id,
                week_start=week_start,
                ingredient_id=ingredient_id,
                quantity=amount,
                stocked_quantity=amount,
                package_size=ingredient.price_quantity,
                package_price=ingredient.price,
            )
        )
        db.execute(
            insert(PantryStock)
            .values(owner_id=user.id, ingredient_id=ingredient_id, quantity=amount)
            .on_conflict_do_update(
                index_elements=[PantryStock.owner_id, PantryStock.ingredient_id],
                set_={"quantity": PantryStock.quantity + amount},
            )
        )
    else:
        if any(str(ingredient_id) in (entry.consumed or {}) for entry in week.entries):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Сначала отмените приготовление блюда с этим ингредиентом.",
            )
        transfers = db.scalars(
            delete(ShoppingPurchase)
            .where(
                ShoppingPurchase.owner_id == user.id,
                ShoppingPurchase.week_start == week_start,
                ShoppingPurchase.ingredient_id == ingredient_id,
            )
            .returning(ShoppingPurchase.stocked_quantity)
        )
        amount = sum(transfers, Decimal(0))
        if amount > 0:
            stock = db.get(PantryStock, (user.id, ingredient_id), with_for_update=True)
            if stock is not None:
                if stock.quantity <= amount:
                    db.delete(stock)
                else:
                    stock.quantity -= amount
    response = shopping_read(db, user.id, week_start, week)
    db.commit()
    return response
