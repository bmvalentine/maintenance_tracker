from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.models import CoverageType
from app.schemas.common import ORMModel
from app.schemas.schedule import MeterValue
from app.schemas.service_type import ServiceTypeRead

Cost = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class UserSummary(ORMModel):
    id: int
    display_name: str


class RecordCreate(BaseModel):
    service_date: date
    meter_reading: MeterValue | None = None  # required for cars; checked against the asset
    service_type_id: int
    provider: str | None = Field(default=None, max_length=120)
    coverage_type: CoverageType = CoverageType.out_of_pocket
    total_cost: Cost = Decimal("0.00")
    campaign_or_ro_number: str | None = Field(default=None, max_length=60)
    notes: str | None = None


class RecordUpdate(BaseModel):
    service_date: date | None = None
    meter_reading: MeterValue | None = None
    service_type_id: int | None = None
    provider: str | None = Field(default=None, max_length=120)
    coverage_type: CoverageType | None = None
    total_cost: Cost | None = None
    campaign_or_ro_number: str | None = Field(default=None, max_length=60)
    notes: str | None = None


class RecordRead(ORMModel):
    id: int
    asset_id: int
    service_date: date
    meter_reading: int | None
    service_type: ServiceTypeRead
    provider: str | None
    coverage_type: CoverageType
    total_cost: Decimal
    campaign_or_ro_number: str | None
    notes: str | None
    created_by: UserSummary
    created_at: datetime
    updated_at: datetime
