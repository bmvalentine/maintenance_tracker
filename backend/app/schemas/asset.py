from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models import AssetType, MeterUnit
from app.schemas.common import ORMModel
from app.schemas.schedule import MeterValue, ScheduleWrite

Year = Annotated[int, Field(ge=1900, le=2100)]


def _normalize_vin(value: object) -> object:
    """Trim and upper-case before length and uniqueness are checked.

    Runs in "before" mode so that padding does not count against max_length, and
    so "1hg..." and "1HG..." cannot both be stored as distinct VINs.
    """
    if not isinstance(value, str):
        return value
    return value.strip().upper() or None


class CarDetailsWrite(BaseModel):
    year: Year
    make: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    vin: str | None = Field(default=None, max_length=17)
    license_plate: str | None = Field(default=None, max_length=20)
    purchase_date: date | None = None
    purchase_odometer: MeterValue | None = None

    _clean_vin = field_validator("vin", mode="before")(_normalize_vin)


class CarDetailsUpdate(BaseModel):
    year: Year | None = None
    make: str | None = Field(default=None, min_length=1, max_length=60)
    model: str | None = Field(default=None, min_length=1, max_length=60)
    vin: str | None = Field(default=None, max_length=17)
    license_plate: str | None = Field(default=None, max_length=20)
    purchase_date: date | None = None
    purchase_odometer: MeterValue | None = None

    _clean_vin = field_validator("vin", mode="before")(_normalize_vin)


class CarDetailsRead(ORMModel):
    year: int
    make: str
    model: str
    vin: str | None
    license_plate: str | None
    purchase_date: date | None
    purchase_odometer: int | None


class AssetCreate(BaseModel):
    type: AssetType = AssetType.car
    name: str = Field(min_length=1, max_length=120)
    notes: str | None = None
    current_meter_reading: MeterValue | None = None
    car_details: CarDetailsWrite | None = None
    # Omit to accept the built-in templates for this asset type; supply a list
    # (including an empty one) to override them entirely (§7).
    schedules: list[ScheduleWrite] | None = None

    @model_validator(mode="after")
    def _validate(self) -> Self:
        if self.type is AssetType.car and self.car_details is None:
            raise ValueError("car_details is required when type is 'car'")

        if self.schedules is not None:
            seen = [s.service_type_id for s in self.schedules]
            if len(seen) != len(set(seen)):
                raise ValueError("each service type may appear at most once in schedules")
        return self


class AssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = None
    active: bool | None = None
    car_details: CarDetailsUpdate | None = None

    # current_meter_reading is deliberately absent: it has a dedicated endpoint
    # that applies the never-go-backwards guard from decision 14.


class AssetRead(ORMModel):
    id: int
    type: AssetType
    name: str
    active: bool
    notes: str | None
    current_meter_reading: int | None
    meter_unit: MeterUnit | None
    car_details: CarDetailsRead | None
    created_at: datetime
    updated_at: datetime


class MeterReadingUpdate(BaseModel):
    reading: MeterValue
    # A meter normally only goes up, so a lower value is treated as a typo unless
    # the caller says otherwise. Correcting a mistyped reading is the exception
    # this exists for.
    allow_decrease: bool = False
