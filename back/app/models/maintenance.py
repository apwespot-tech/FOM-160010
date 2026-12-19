from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class MaintenanceRule(TimestampMixin, Base):
    __tablename__ = "maintenance_rules"
    __table_args__ = (
        CheckConstraint(
            "interval_km IS NOT NULL OR interval_months IS NOT NULL",
            name="ck_maintenance_rule_has_interval",
        ),
        CheckConstraint(
            "interval_km IS NULL OR interval_km > 0",
            name="ck_maintenance_rule_km_positive",
        ),
        CheckConstraint(
            "interval_months IS NULL OR interval_months > 0",
            name="ck_maintenance_rule_months_positive",
        ),
        CheckConstraint(
            "baseline_odometer_km >= 0",
            name="ck_maintenance_rule_baseline_odo_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    car_id: Mapped[int] = mapped_column(
        ForeignKey("cars.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    interval_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    interval_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    baseline_date: Mapped[date] = mapped_column(Date, nullable=False)
    baseline_odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        Index("ix_maintenance_records_car_rule", "car_id", "maintenance_rule_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    car_id: Mapped[int] = mapped_column(
        ForeignKey("cars.id", ondelete="CASCADE"), index=True, nullable=False
    )
    maintenance_rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("maintenance_rules.id", ondelete="SET NULL"), nullable=True
    )
    odometer_reading_id: Mapped[int] = mapped_column(
        ForeignKey("odometer_readings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    works: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
