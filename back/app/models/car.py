from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class Car(TimestampMixin, Base):
    __tablename__ = "cars"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    make: Mapped[str] = mapped_column(String(60), nullable=False)
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    vin: Mapped[str | None] = mapped_column(String(17), nullable=True)
    plate_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
    nickname: Mapped[str | None] = mapped_column(String(60), nullable=True)

    body_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    fuel_type: Mapped[str] = mapped_column(String(32), nullable=False, default="АИ-95")
    transmission: Mapped[str | None] = mapped_column(String(32), nullable=True)
    engine_volume_l: Mapped[Decimal | None] = mapped_column(Numeric(3, 1), nullable=True)
    power_hp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tank_capacity_l: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    color: Mapped[str | None] = mapped_column(String(40), nullable=True)

    user: Mapped[User] = relationship(back_populates="cars")
