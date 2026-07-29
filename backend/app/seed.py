"""Built-in vocabulary and per-asset-type schedule templates (§4.5, §4.7)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AssetType, DueRule, ServiceType


@dataclass(frozen=True)
class BuiltinServiceType:
    key: str
    label: str
    sort_order: int


@dataclass(frozen=True)
class ScheduleTemplate:
    service_type_key: str
    interval_meter: int | None
    interval_days: int | None
    due_rule: DueRule


# Note the absence of a "recall" service type. §4.4's design rule keeps *what was
# done* separate from *who paid*: a recall repair is logged with its real service
# type (e.g. brake_service) and coverage_type=recall.
BUILTIN_SERVICE_TYPES: tuple[BuiltinServiceType, ...] = (
    BuiltinServiceType("engine_oil_and_filter", "Engine Oil & Filter", 10),
    BuiltinServiceType("tire_rotation", "Tire Rotation", 20),
    BuiltinServiceType("brake_fluid", "Brake Fluid", 30),
    BuiltinServiceType("coolant", "Coolant", 40),
    BuiltinServiceType("engine_air_filter", "Engine Air Filter", 50),
    BuiltinServiceType("cabin_air_filter", "Cabin Air Filter", 60),
    BuiltinServiceType("state_inspection", "State Inspection / Registration Renewal", 70),
    BuiltinServiceType("brake_service", "Brake Service", 80),
    BuiltinServiceType("tires_replaced", "Tires Replaced", 90),
    BuiltinServiceType("wheel_alignment", "Wheel Alignment", 100),
    BuiltinServiceType("battery", "Battery", 110),
    BuiltinServiceType("transmission_fluid", "Transmission Fluid", 120),
    BuiltinServiceType("spark_plugs", "Spark Plugs", 130),
    BuiltinServiceType("wiper_blades", "Wiper Blades", 140),
    BuiltinServiceType("diagnostic", "Diagnostic / Inspection", 150),
    BuiltinServiceType("other", "Other", 999),
)

# Defaults offered when a car is created. Every value is editable or removable in
# the Add-car form before saving (§7).
CAR_SCHEDULE_TEMPLATES: tuple[ScheduleTemplate, ...] = (
    ScheduleTemplate("engine_oil_and_filter", 7_500, 365, DueRule.whichever_first),
    ScheduleTemplate("tire_rotation", 7_500, None, DueRule.meter_only),
    ScheduleTemplate("brake_fluid", None, 1_095, DueRule.time_only),
    ScheduleTemplate("coolant", 100_000, 3_650, DueRule.whichever_first),
    ScheduleTemplate("engine_air_filter", 30_000, 1_095, DueRule.whichever_first),
    ScheduleTemplate("cabin_air_filter", 15_000, 365, DueRule.whichever_first),
    ScheduleTemplate("state_inspection", None, 365, DueRule.time_only),
)

SCHEDULE_TEMPLATES_BY_ASSET_TYPE: dict[AssetType, tuple[ScheduleTemplate, ...]] = {
    AssetType.car: CAR_SCHEDULE_TEMPLATES,
}


def seed_service_types(db: Session) -> int:
    """Insert any missing built-in service types. Idempotent.

    Existing rows are left alone so a user's edits to a built-in label survive
    re-running this.
    """
    existing = set(db.scalars(select(ServiceType.key)).all())
    added = 0
    for builtin in BUILTIN_SERVICE_TYPES:
        if builtin.key in existing:
            continue
        db.add(
            ServiceType(
                key=builtin.key,
                label=builtin.label,
                is_builtin=True,
                active=True,
                sort_order=builtin.sort_order,
            )
        )
        added += 1
    db.commit()
    return added
