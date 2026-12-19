from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum as SAEnum,
    ForeignKey,
    Numeric,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import ExpenseCategory

_expense_category_enum = SAEnum(
    ExpenseCategory,
    name="expense_category",
    native_enum=False,
    values_callable=lambda enum_cls: [item.value for item in enum_cls],
    create_constraint=True,
    validate_strings=True,
)


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_expense_amount_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    car_id: Mapped[int] = mapped_column(
        ForeignKey("cars.id", ondelete="CASCADE"), index=True, nullable=False
    )
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    category: Mapped[ExpenseCategory] = mapped_column(
        _expense_category_enum, nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    fuel_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("fuel_entries.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    maintenance_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("maintenance_records.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
