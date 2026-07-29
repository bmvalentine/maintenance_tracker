from __future__ import annotations

from enum import StrEnum


class AssetType(StrEnum):
    car = "car"


class MeterUnit(StrEnum):
    miles = "miles"


class CoverageType(StrEnum):
    out_of_pocket = "out_of_pocket"
    manufacturer_warranty = "manufacturer_warranty"
    recall = "recall"
    goodwill = "goodwill"
    other = "other"


COVERED_BY_OTHERS = frozenset(
    {
        CoverageType.manufacturer_warranty,
        CoverageType.recall,
        CoverageType.goodwill,
    }
)


class DueRule(StrEnum):
    whichever_first = "whichever_first"
    meter_only = "meter_only"
    time_only = "time_only"


class ScheduleStatus(StrEnum):
    """Computed at read time from interval + last performed; never persisted (§4.5)."""

    ok = "ok"
    due_soon = "due_soon"
    overdue = "overdue"
    unknown = "unknown"
