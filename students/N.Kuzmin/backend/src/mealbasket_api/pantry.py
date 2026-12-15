from fastapi import APIRouter
from mealbasket_core import Unit
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import joinedload

from .calculations import converted_quantity
from .catalog import owned_ingredients
from .dependencies import CurrentUser, Db
from .models import PantryStock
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
    ingredient = owned_ingredients(db, user.id, {ingredient_id})[ingredient_id]
    quantity = converted_quantity(payload.quantity, payload.unit, ingredient)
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
