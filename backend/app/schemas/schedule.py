from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.models import CoverageType, DueRule, ScheduleStatus
from app.schemas.service_type import ServiceTypeRead

PositiveInterval = Annotated[int, Field(gt=0)]
MeterValue = Annotated[int, Field(ge=0)]


def validate_intervals_against_due_rule(
    due_rule: DueRule, interval_meter: int | None, interval_days: int | None
) -> None:
    """Mirror the schedule CHECK constraint, and reject unused intervals too.

    The database only requires that the intervals a rule *needs* are present.
    Rejecting the ones it ignores as well keeps the UI from displaying a number
    that silently has no effect on the due date.
    """
    uses_meter = due_rule in (DueRule.meter_only, DueRule.whichever_first)
    uses_days = due_rule in (DueRule.time_only, DueRule.whichever_first)

    if uses_meter and interval_meter is None:
        raise ValueError(f"due_rule '{due_rule}' requires interval_meter")
    if uses_days and interval_days is None:
        raise ValueError(f"due_rule '{due_rule}' requires interval_days")
    if not uses_meter and interval_meter is not None:
        raise ValueError(f"due_rule '{due_rule}' ignores interval_meter; leave it unset")
    if not uses_days and interval_days is not None:
        raise ValueError(f"due_rule '{due_rule}' ignores interval_days; leave it unset")


class ScheduleWrite(BaseModel):
    """A schedule as supplied when creating an asset (§7 Add-car form)."""

    service_type_id: int
    interval_meter: PositiveInterval | None = None
    interval_days: PositiveInterval | None = None
    due_rule: DueRule = DueRule.whichever_first
    last_performed_date: date | None = None
    last_performed_meter_reading: MeterValue | None = None

    @model_validator(mode="after")
    def _check_intervals(self) -> Self:
        validate_intervals_against_due_rule(self.due_rule, self.interval_meter, self.interval_days)
        return self


class ScheduleUpdate(BaseModel):
    interval_meter: PositiveInterval | None = None
    interval_days: PositiveInterval | None = None
    due_rule: DueRule | None = None
    last_performed_date: date | None = None
    last_performed_meter_reading: MeterValue | None = None
    # The §4.5 manual override, for when a record's service type doesn't match
    # the schedule it should count against.
    last_performed_record_id: int | None = None
    active: bool | None = None


class ScheduleTemplateRead(BaseModel):
    """A suggested default for prefilling the Add-car form (§4.5)."""

    service_type_id: int
    service_type_key: str
    service_type_label: str
    interval_meter: int | None
    interval_days: int | None
    due_rule: DueRule


class ScheduleRead(BaseModel):
    id: int
    asset_id: int
    service_type: ServiceTypeRead
    interval_meter: int | None
    interval_days: int | None
    due_rule: DueRule
    active: bool
    last_performed_record_id: int | None
    # True when the link was pinned by hand rather than derived by auto-linking.
    manual_link: bool

    # Resolved from the linked record when there is one, else the override fields.
    last_performed_date: date | None
    last_performed_meter_reading: int | None

    # Computed at read time, never stored (§4.5).
    next_due_meter_reading: int | None
    next_due_date: date | None
    status: ScheduleStatus
    meter_remaining: int | None
    days_remaining: int | None

    created_at: datetime
    updated_at: datetime


class ScheduleComplete(BaseModel):
    """Log a service against a schedule from the Schedules screen (§7)."""

    service_date: date
    meter_reading: MeterValue | None = None
    provider: str | None = Field(default=None, max_length=120)
    coverage_type: CoverageType = CoverageType.out_of_pocket
    total_cost: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)] = Decimal("0.00")
    campaign_or_ro_number: str | None = Field(default=None, max_length=60)
    notes: str | None = None
