from fastapi import APIRouter
from mealbasket_core import Unit
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import joinedload

from .calculations import converted_quantity
from .catalog import lock_ingredient
from .dependencies import CurrentUser, Db
from .models import PantryStock, ShoppingPurchase
from .schemas import PantryInput, PantryRead, RecordId

router = APIRouter(prefix="/pantry", tags=["pantry"])


@router.get("")
def list_pantry(db: Db, user: CurrentUser) -> list[PantryRead]:
    stocks = db.scalars(
        select(PantryStock)
        .options(joinedload(PantryStock.ingredient))
        .where(PantryStock.owner_id == user.id)
        .order_by(PantryStock.ingredient_id)
    )
    return [
        PantryRead(
            ingredient_id=stock.ingredient_id,
            quantity=stock.quantity,
            unit=Unit(stock.ingredient.unit),
        )
        for stock in stocks
    ]


@router.put("/{ingredient_id}")
def put_pantry(
    ingredient_id: RecordId, payload: PantryInput, db: Db, user: CurrentUser
) -> PantryRead:
    ingredient = lock_ingredient(db, user.id, ingredient_id)
    quantity = converted_quantity(payload.quantity, payload.unit, ingredient)
    # Once a transfer has been written off by a correction, unchecking the
    # original purchase must not remove a later, unrelated manual refill.
    remaining = quantity
    for batch in db.scalars(
        select(ShoppingPurchase)
        .where(
            ShoppingPurchase.owner_id == user.id,
            ShoppingPurchase.ingredient_id == ingredient_id,
            ShoppingPurchase.stocked_quantity > 0,
        )
        .order_by(ShoppingPurchase.id.desc())
        .with_for_update()
    ):
        batch.stocked_quantity = min(batch.stocked_quantity, remaining)
        remaining -= batch.stocked_quantity
    if quantity == 0:
        db.execute(
            delete(PantryStock).where(
                PantryStock.owner_id == user.id,
                PantryStock.ingredient_id == ingredient_id,
            )
        )
    else:
        db.execute(
            insert(PantryStock)
            .values(owner_id=user.id, ingredient_id=ingredient_id, quantity=quantity)
            .on_conflict_do_update(
                index_elements=[PantryStock.owner_id, PantryStock.ingredient_id],
                set_={"quantity": quantity},
            )
        )
    db.commit()
    return PantryRead(
        ingredient_id=ingredient_id, quantity=quantity, unit=Unit(ingredient.unit)
    )
