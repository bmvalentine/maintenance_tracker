from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import DueRule

if TYPE_CHECKING:
    from app.models.asset import Asset
    from app.models.record import MaintenanceRecord
    from app.models.service_type import ServiceType


class MaintenanceSchedule(Base, TimestampMixin):
    __tablename__ = "maintenance_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    service_type_id: Mapped[int] = mapped_column(
        ForeignKey("service_types.id", ondelete="RESTRICT"), index=True
    )

    interval_meter: Mapped[int | None]
    interval_days: Mapped[int | None]
    due_rule: Mapped[DueRule] = mapped_column(default=DueRule.whichever_first)

    # Preferred source of "last performed". The two override columns are the
    # fallback when no history record exists, e.g. a baseline seeded from memory.
    last_performed_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("maintenance_records.id", ondelete="SET NULL")
    )
    last_performed_date: Mapped[date | None]
    last_performed_meter_reading: Mapped[int | None]

    # Distinguishes a link the user set by hand (§4.5's override for mismatched
    # service-type naming) from one auto-linking maintains. Without it, either
    # auto-linking clobbers the user's choice or stale auto-links never clear.
    manual_link: Mapped[bool] = mapped_column(default=False)

    active: Mapped[bool] = mapped_column(default=True, index=True)

    asset: Mapped[Asset] = relationship(back_populates="schedules")
    service_type: Mapped[ServiceType] = relationship(lazy="joined")
    last_performed_record: Mapped[MaintenanceRecord | None] = relationship(lazy="joined")

    __table_args__ = (
        # One *active* schedule per service type per asset. This is what makes §4.5
        # auto-linking deterministic: a saved record has exactly one candidate
        # schedule or none, never a tie to break.
        Index(
            "uq_active_schedule_per_asset_service_type",
            "asset_id",
            "service_type_id",
            unique=True,
            sqlite_where=text("active = 1"),
            postgresql_where=text("active = true"),
        ),
        CheckConstraint(
            "(due_rule = 'meter_only' AND interval_meter IS NOT NULL) "
            "OR (due_rule = 'time_only' AND interval_days IS NOT NULL) "
            "OR (due_rule = 'whichever_first' "
            "AND interval_meter IS NOT NULL AND interval_days IS NOT NULL)",
            name="interval_matches_due_rule",
        ),
        CheckConstraint(
            "interval_meter IS NULL OR interval_meter > 0", name="interval_meter_positive"
        ),
        CheckConstraint(
            "interval_days IS NULL OR interval_days > 0", name="interval_days_positive"
        ),
    )

    def __repr__(self) -> str:
        return f"<MaintenanceSchedule {self.id} asset={self.asset_id}>"
