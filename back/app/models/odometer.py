from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import OdometerSource

_odometer_source_enum = SAEnum(
    OdometerSource,
    name="odometer_source",
    native_enum=False,
    values_callable=lambda enum_cls: [item.value for item in enum_cls],
    create_constraint=True,
    validate_strings=True,
)


class OdometerReading(TimestampMixin, Base):
    __tablename__ = "odometer_readings"
    __table_args__ = (
        CheckConstraint("value_km >= 0", name="ck_odometer_value_non_negative"),
        CheckConstraint("value_km <= 3000000", name="ck_odometer_value_max"),
        Index("ix_odometer_car_date_id", "car_id", "reading_date", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    car_id: Mapped[int] = mapped_column(
        ForeignKey("cars.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reading_date: Mapped[date] = mapped_column(Date, nullable=False)
    value_km: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[OdometerSource] = mapped_column(
        _odometer_source_enum, nullable=False, default=OdometerSource.MANUAL
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class OdometerCorrection(Base):
    __tablename__ = "odometer_corrections"

    id: Mapped[int] = mapped_column(primary_key=True)
    reading_id: Mapped[int] = mapped_column(
        ForeignKey("odometer_readings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    old_value_km: Mapped[int] = mapped_column(Integer, nullable=False)
    new_value_km: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    corrected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
