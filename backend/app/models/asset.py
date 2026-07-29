from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import AssetType, MeterUnit

if TYPE_CHECKING:
    from app.models.record import MaintenanceRecord
    from app.models.schedule import MaintenanceSchedule


class Asset(Base, TimestampMixin):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[AssetType] = mapped_column(default=AssetType.car, index=True)
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(default=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    # The meter lives on Asset rather than in the car sub-table: the dashboard and
    # every due-date computation need it for any asset type (§4.6).
    current_meter_reading: Mapped[int | None]
    meter_unit: Mapped[MeterUnit | None]  # NULL = this asset has no meter

    car_details: Mapped[CarDetails | None] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="joined",
    )
    records: Mapped[list[MaintenanceRecord]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )
    schedules: Mapped[list[MaintenanceSchedule]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "current_meter_reading IS NULL OR current_meter_reading >= 0",
            name="meter_reading_non_negative",
        ),
        # A reading with no unit is unreadable by anything that has to display or
        # compare it, so the database refuses the combination outright.
        CheckConstraint(
            "current_meter_reading IS NULL OR meter_unit IS NOT NULL",
            name="meter_reading_requires_unit",
        ),
    )

    def __repr__(self) -> str:
        return f"<Asset {self.id} {self.name!r}>"


class CarDetails(Base):
    __tablename__ = "car_details"

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    year: Mapped[int]
    make: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(60))
    vin: Mapped[str | None] = mapped_column(String(17), unique=True)
    license_plate: Mapped[str | None] = mapped_column(String(20))
    purchase_date: Mapped[date | None]
    purchase_odometer: Mapped[int | None]  # car vocabulary is correct in the car table

    asset: Mapped[Asset] = relationship(back_populates="car_details")

    __table_args__ = (
        CheckConstraint("year BETWEEN 1900 AND 2100", name="year_plausible"),
        CheckConstraint(
            "purchase_odometer IS NULL OR purchase_odometer >= 0",
            name="purchase_odometer_non_negative",
        ),
    )
