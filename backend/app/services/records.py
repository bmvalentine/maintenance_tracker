from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, NotFound
from app.models import Asset, AssetType, CoverageType, MaintenanceRecord, ServiceType, User
from app.schemas.record import RecordCreate, RecordUpdate
from app.services.assets import roll_up_meter_reading
from app.services.schedules import relink_for

# Asset types whose records must carry a meter reading (§4.4).
METER_REQUIRED_TYPES = frozenset({AssetType.car})


def get_record(db: Session, record_id: int) -> MaintenanceRecord:
    record = db.get(MaintenanceRecord, record_id)
    if record is None:
        raise NotFound("Maintenance record", record_id)
    return record


def list_records(
    db: Session,
    *,
    asset_id: int | None = None,
    service_type_id: int | None = None,
    coverage_type: CoverageType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[MaintenanceRecord]:
    stmt = select(MaintenanceRecord)

    if asset_id is not None:
        stmt = stmt.where(MaintenanceRecord.asset_id == asset_id)
    if service_type_id is not None:
        stmt = stmt.where(MaintenanceRecord.service_type_id == service_type_id)
    if coverage_type is not None:
        stmt = stmt.where(MaintenanceRecord.coverage_type == coverage_type)
    if start_date is not None:
        stmt = stmt.where(MaintenanceRecord.service_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(MaintenanceRecord.service_date <= end_date)

    # Newest first, with id as a tiebreaker so same-day records have a stable order.
    stmt = stmt.order_by(MaintenanceRecord.service_date.desc(), MaintenanceRecord.id.desc())

    if offset:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)

    return list(db.scalars(stmt).unique().all())


def _require_service_type(db: Session, service_type_id: int) -> ServiceType:
    service_type = db.get(ServiceType, service_type_id)
    if service_type is None:
        raise BadRequest(f"Unknown service_type_id: {service_type_id}")
    return service_type


def _require_meter_reading(asset: Asset, meter_reading: int | None) -> None:
    if asset.type in METER_REQUIRED_TYPES and meter_reading is None:
        raise BadRequest(f"meter_reading is required for {asset.type} assets")


def create_record(
    db: Session, *, asset: Asset, payload: RecordCreate, created_by: User
) -> MaintenanceRecord:
    _require_service_type(db, payload.service_type_id)
    _require_meter_reading(asset, payload.meter_reading)

    record = MaintenanceRecord(
        asset_id=asset.id,
        service_date=payload.service_date,
        meter_reading=payload.meter_reading,
        service_type_id=payload.service_type_id,
        provider=payload.provider,
        coverage_type=payload.coverage_type,
        total_cost=payload.total_cost,
        campaign_or_ro_number=payload.campaign_or_ro_number,
        notes=payload.notes,
        created_by_id=created_by.id,
    )
    db.add(record)
    db.flush()  # assign an id so auto-linking can see this record

    roll_up_meter_reading(asset, payload.meter_reading)
    relink_for(db, asset_id=asset.id, service_type_ids={record.service_type_id})

    db.commit()
    db.refresh(record)
    return record


def update_record(
    db: Session, record: MaintenanceRecord, payload: RecordUpdate
) -> MaintenanceRecord:
    fields = payload.model_dump(exclude_unset=True)

    if "service_type_id" in fields:
        _require_service_type(db, fields["service_type_id"])

    if "meter_reading" in fields:
        _require_meter_reading(record.asset, fields["meter_reading"])

    # Changing the service type or the date can move which record is a schedule's
    # most recent match, on both the old and the new service type.
    touched = {record.service_type_id, fields.get("service_type_id", record.service_type_id)}

    for key, value in fields.items():
        setattr(record, key, value)

    # created_by is not editable: §4.4 defines it as who logged the record.
    roll_up_meter_reading(record.asset, record.meter_reading)
    db.flush()
    relink_for(db, asset_id=record.asset_id, service_type_ids=touched)

    db.commit()
    db.refresh(record)
    return record


def delete_record(db: Session, record: MaintenanceRecord) -> None:
    """Hard delete, then re-link any schedule that pointed at this record.

    The asset meter is deliberately left alone. It is a high-water mark, and
    recomputing it from the remaining records would discard standalone readings
    that have no backing record. Correct it via
    POST /assets/{id}/meter-reading with allow_decrease if it is now wrong.
    """
    asset_id = record.asset_id
    service_type_id = record.service_type_id

    db.delete(record)
    # Flush the delete so ON DELETE SET NULL fires before we look for a
    # replacement, then expire so the stale link is not read back from identity map.
    db.flush()
    db.expire_all()

    relink_for(db, asset_id=asset_id, service_type_ids={service_type_id})
    db.commit()
