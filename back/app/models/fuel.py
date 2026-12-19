from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class FuelEntry(TimestampMixin, Base):
    __tablename__ = "fuel_entries"
    __table_args__ = (
        CheckConstraint("volume_l > 0", name="ck_fuel_volume_positive"),
        CheckConstraint("total_cost >= 0", name="ck_fuel_cost_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    car_id: Mapped[int] = mapped_column(
        ForeignKey("cars.id", ondelete="CASCADE"), index=True, nullable=False
    )
    odometer_reading_id: Mapped[int] = mapped_column(
        ForeignKey("odometer_readings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    volume_l: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_full_tank: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fuel_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    station: Mapped[str | None] = mapped_column(String(100), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
