from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, NotFound
from app.models import (
    Asset,
    AssetType,
    CarDetails,
    MaintenanceSchedule,
    MeterUnit,
    ServiceType,
)
from app.schemas.asset import AssetCreate, AssetUpdate
from app.schemas.schedule import ScheduleTemplateRead, ScheduleWrite
from app.seed import SCHEDULE_TEMPLATES_BY_ASSET_TYPE

# Phase 1 measures cars in miles and has no UI to change it (§4.3).
DEFAULT_METER_UNIT: dict[AssetType, MeterUnit | None] = {AssetType.car: MeterUnit.miles}


def list_assets(db: Session, *, include_archived: bool = False) -> list[Asset]:
    stmt = select(Asset).order_by(Asset.name)
    if not include_archived:
        stmt = stmt.where(Asset.active.is_(True))
    return list(db.scalars(stmt).unique().all())


def get_asset(db: Session, asset_id: int) -> Asset:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise NotFound("Asset", asset_id)
    return asset


def _resolve_service_types(db: Session, service_type_ids: set[int]) -> dict[int, ServiceType]:
    if not service_type_ids:
        return {}
    found = {
        st.id: st
        for st in db.scalars(select(ServiceType).where(ServiceType.id.in_(service_type_ids)))
    }
    missing = sorted(service_type_ids - found.keys())
    if missing:
        raise BadRequest(f"Unknown service_type_id(s): {missing}")
    return found


def default_schedule_templates(db: Session, asset_type: AssetType) -> list[ScheduleTemplateRead]:
    """Built-in defaults for prefilling the Add-asset form, with IDs resolved."""
    templates = SCHEDULE_TEMPLATES_BY_ASSET_TYPE.get(asset_type, ())
    if not templates:
        return []

    by_key = {
        st.key: st
        for st in db.scalars(
            select(ServiceType).where(ServiceType.key.in_([t.service_type_key for t in templates]))
        )
    }

    resolved: list[ScheduleTemplateRead] = []
    for template in templates:
        service_type = by_key.get(template.service_type_key)
        if service_type is None:
            # The vocabulary has not been seeded, or a built-in row was deleted.
            # Skipping is better than failing asset creation over a default.
            continue
        resolved.append(
            ScheduleTemplateRead(
                service_type_id=service_type.id,
                service_type_key=service_type.key,
                service_type_label=service_type.label,
                interval_meter=template.interval_meter,
                interval_days=template.interval_days,
                due_rule=template.due_rule,
            )
        )
    return resolved


def _schedules_to_create(db: Session, payload: AssetCreate) -> list[ScheduleWrite]:
    if payload.schedules is not None:
        _resolve_service_types(db, {s.service_type_id for s in payload.schedules})
        return payload.schedules

    return [
        ScheduleWrite(
            service_type_id=template.service_type_id,
            interval_meter=template.interval_meter,
            interval_days=template.interval_days,
            due_rule=template.due_rule,
        )
        for template in default_schedule_templates(db, payload.type)
    ]


def create_asset(db: Session, payload: AssetCreate) -> Asset:
    schedules = _schedules_to_create(db, payload)

    asset = Asset(
        type=payload.type,
        name=payload.name,
        notes=payload.notes,
        current_meter_reading=payload.current_meter_reading,
        # Set even when there is no reading yet, since the unit is a property of
        # the asset type rather than of having been read.
        meter_unit=DEFAULT_METER_UNIT.get(payload.type),
        active=True,
    )

    if payload.car_details is not None:
        asset.car_details = CarDetails(**payload.car_details.model_dump())

    asset.schedules = [
        MaintenanceSchedule(
            service_type_id=s.service_type_id,
            interval_meter=s.interval_meter,
            interval_days=s.interval_days,
            due_rule=s.due_rule,
            last_performed_date=s.last_performed_date,
            last_performed_meter_reading=s.last_performed_meter_reading,
            active=True,
        )
        for s in schedules
    ]

    db.add(asset)
    _commit_translating_conflicts(db)
    db.refresh(asset)
    return asset


def update_asset(db: Session, asset: Asset, payload: AssetUpdate) -> Asset:
    fields = payload.model_dump(exclude_unset=True)
    car_details_fields = fields.pop("car_details", None)

    for key, value in fields.items():
        setattr(asset, key, value)

    if car_details_fields is not None:
        if asset.car_details is None:
            raise BadRequest("This asset has no car details to update")
        for key, value in car_details_fields.items():
            setattr(asset.car_details, key, value)

    _commit_translating_conflicts(db)
    db.refresh(asset)
    return asset


def archive_asset(db: Session, asset: Asset) -> None:
    """Soft delete (§4.3). History and schedules are preserved."""
    asset.active = False
    db.commit()


def set_meter_reading(db: Session, asset: Asset, reading: int, *, allow_decrease: bool) -> Asset:
    current = asset.current_meter_reading
    if current is not None and reading < current and not allow_decrease:
        raise Conflict(
            f"New reading {reading} is below the current {current}. "
            "Resend with allow_decrease=true to correct a mistyped value."
        )

    asset.current_meter_reading = reading
    if asset.meter_unit is None:
        asset.meter_unit = DEFAULT_METER_UNIT.get(asset.type)
    db.commit()
    db.refresh(asset)
    return asset


def roll_up_meter_reading(asset: Asset, reading: int | None) -> None:
    """Raise the asset meter from a service record, never lower it (decision 14).

    Back-dating a record from before the last service must not roll the odometer
    backwards. Caller commits.
    """
    if reading is None:
        return
    if asset.current_meter_reading is None or reading > asset.current_meter_reading:
        asset.current_meter_reading = reading
        if asset.meter_unit is None:
            asset.meter_unit = DEFAULT_METER_UNIT.get(asset.type)


def _commit_translating_conflicts(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        message = str(exc.orig)
        if "car_details.vin" in message:
            raise Conflict("That VIN is already assigned to another asset") from exc
        if "maintenance_schedules.asset_id" in message:
            raise Conflict(
                "An active schedule already exists for that asset and service type"
            ) from exc
        raise
