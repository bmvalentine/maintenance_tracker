"""SQLAlchemy models.

Every model is imported here so that ``Base.metadata`` is fully populated by a
single import, which Alembic autogenerate and the test fixtures both rely on.
"""

from app.models.asset import Asset, CarDetails
from app.models.base import Base, TimestampMixin
from app.models.enums import (
    AssetType,
    CoverageType,
    DueRule,
    MeterUnit,
    ScheduleStatus,
)
from app.models.record import MaintenanceRecord
from app.models.schedule import MaintenanceSchedule
from app.models.service_type import ServiceType
from app.models.user import User

__all__ = [
    "Asset",
    "AssetType",
    "Base",
    "CarDetails",
    "CoverageType",
    "DueRule",
    "MaintenanceRecord",
    "MaintenanceSchedule",
    "MeterUnit",
    "ScheduleStatus",
    "ServiceType",
    "TimestampMixin",
    "User",
]
