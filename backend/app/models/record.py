from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import CoverageType

if TYPE_CHECKING:
    from app.models.asset import Asset
    from app.models.service_type import ServiceType
    from app.models.user import User


class MaintenanceRecord(Base, TimestampMixin):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    # No standalone index on asset_id or coverage_type: both composite indexes below
    # already lead with asset_id, and coverage_type has five distinct values.
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))
    service_date: Mapped[date] = mapped_column(index=True)
    meter_reading: Mapped[int | None]  # required for cars; enforced in the schema layer
    service_type_id: Mapped[int] = mapped_column(
        ForeignKey("service_types.id", ondelete="RESTRICT"), index=True
    )
    provider: Mapped[str | None] = mapped_column(String(120))
    coverage_type: Mapped[CoverageType] = mapped_column(default=CoverageType.out_of_pocket)
    total_cost: Mapped[Decimal]
    campaign_or_ro_number: Mapped[str | None] = mapped_column(String(60))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    asset: Mapped[Asset] = relationship(back_populates="records")
    service_type: Mapped[ServiceType] = relationship(lazy="joined")
    created_by: Mapped[User] = relationship(back_populates="records_created", lazy="joined")

    __table_args__ = (
        # §4.5 auto-linking finds the newest matching record by asset + service type.
        Index("ix_records_asset_service_date", "asset_id", "service_type_id", "service_date"),
        # §5.2 spend report filters on coverage + date, grouped by asset.
        Index("ix_records_asset_coverage_date", "asset_id", "coverage_type", "service_date"),
        CheckConstraint("total_cost >= 0", name="total_cost_non_negative"),
        CheckConstraint(
            "meter_reading IS NULL OR meter_reading >= 0", name="meter_reading_non_negative"
        ),
    )

    def __repr__(self) -> str:
        return f"<MaintenanceRecord {self.id} asset={self.asset_id} {self.service_date}>"
