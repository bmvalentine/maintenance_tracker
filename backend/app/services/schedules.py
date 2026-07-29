"""Due-date computation (§5.1) and record/schedule auto-linking (§4.5)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.errors import BadRequest, Conflict, NotFound, UnprocessableEntity
from app.models import (
    Asset,
    DueRule,
    MaintenanceRecord,
    MaintenanceSchedule,
    ScheduleStatus,
    ServiceType,
)
from app.schemas.schedule import (
    ScheduleRead,
    ScheduleWrite,
    validate_intervals_against_due_rule,
)
from app.schemas.service_type import ServiceTypeRead

# Worst first. `unknown` outranks `ok` for the same reason a half-evaluable
# schedule reports `unknown`: a thing we could not assess must not be rolled up
# into a clean bill of health. Sorting and roll-up both read from this tuple so
# they cannot disagree.
SEVERITY_ORDER: tuple[ScheduleStatus, ...] = (
    ScheduleStatus.overdue,
    ScheduleStatus.due_soon,
    ScheduleStatus.unknown,
    ScheduleStatus.ok,
)


@dataclass(frozen=True)
class DueComputation:
    next_due_meter_reading: int | None
    next_due_date: date | None
    status: ScheduleStatus
    meter_remaining: int | None
    days_remaining: int | None
    last_performed_date: date | None
    last_performed_meter_reading: int | None


def effective_last_performed(schedule: MaintenanceSchedule) -> tuple[date | None, int | None]:
    """Resolve "last performed" from the linked record, else the override fields.

    A linked record supersedes the overrides entirely rather than being merged
    with them, so the answer always comes from one coherent source (§4.5).
    """
    record = schedule.last_performed_record
    if record is not None:
        return record.service_date, record.meter_reading
    return schedule.last_performed_date, schedule.last_performed_meter_reading


def _half_status(remaining: int, threshold: int) -> ScheduleStatus:
    if remaining <= 0:
        return ScheduleStatus.overdue
    if remaining <= threshold:
        return ScheduleStatus.due_soon
    return ScheduleStatus.ok


def compute_due(
    schedule: MaintenanceSchedule,
    *,
    current_meter_reading: int | None,
    today: date | None = None,
    meter_threshold: int | None = None,
    day_threshold: int | None = None,
) -> DueComputation:
    settings = get_settings()
    today = today or date.today()
    meter_threshold = (
        settings.due_soon_meter_threshold if meter_threshold is None else meter_threshold
    )
    day_threshold = settings.due_soon_day_threshold if day_threshold is None else day_threshold

    last_date, last_meter = effective_last_performed(schedule)

    uses_meter = schedule.due_rule in (DueRule.meter_only, DueRule.whichever_first)
    uses_time = schedule.due_rule in (DueRule.time_only, DueRule.whichever_first)

    next_meter: int | None = None
    meter_remaining: int | None = None
    meter_status: ScheduleStatus | None = None
    if uses_meter and schedule.interval_meter is not None and last_meter is not None:
        next_meter = last_meter + schedule.interval_meter
        if current_meter_reading is not None:
            meter_remaining = next_meter - current_meter_reading
            meter_status = _half_status(meter_remaining, meter_threshold)

    next_date: date | None = None
    days_remaining: int | None = None
    date_status: ScheduleStatus | None = None
    if uses_time and schedule.interval_days is not None and last_date is not None:
        next_date = last_date + timedelta(days=schedule.interval_days)
        days_remaining = (next_date - today).days
        date_status = _half_status(days_remaining, day_threshold)

    known = [s for s in (meter_status, date_status) if s is not None]
    expected = int(uses_meter) + int(uses_time)

    # A definite overdue or due-soon is reported even when the other half is
    # unknown, since more information could only make it worse. But "ok" is
    # withheld until every half the rule uses could actually be checked —
    # otherwise a missing baseline would read as reassurance.
    if ScheduleStatus.overdue in known:
        status = ScheduleStatus.overdue
    elif ScheduleStatus.due_soon in known:
        status = ScheduleStatus.due_soon
    elif len(known) < expected:
        status = ScheduleStatus.unknown
    else:
        status = ScheduleStatus.ok

    return DueComputation(
        next_due_meter_reading=next_meter,
        next_due_date=next_date,
        status=status,
        meter_remaining=meter_remaining,
        days_remaining=days_remaining,
        last_performed_date=last_date,
        last_performed_meter_reading=last_meter,
    )


def worst_status(statuses: list[ScheduleStatus]) -> ScheduleStatus:
    for candidate in SEVERITY_ORDER:
        if candidate in statuses:
            return candidate
    # Nothing tracked is not the same as nothing assessable: an asset with no
    # schedules has nothing wrong with it (decision 26).
    return ScheduleStatus.ok


def get_schedule(db: Session, schedule_id: int) -> MaintenanceSchedule:
    schedule = db.get(MaintenanceSchedule, schedule_id)
    if schedule is None:
        raise NotFound("Maintenance schedule", schedule_id)
    return schedule


def list_schedules(
    db: Session, *, asset_id: int | None = None, include_inactive: bool = False
) -> list[MaintenanceSchedule]:
    stmt = select(MaintenanceSchedule)
    if asset_id is not None:
        stmt = stmt.where(MaintenanceSchedule.asset_id == asset_id)
    if not include_inactive:
        stmt = stmt.where(MaintenanceSchedule.active.is_(True))
    return list(db.scalars(stmt.order_by(MaintenanceSchedule.id)).unique().all())


def create_schedule(db: Session, *, asset: Asset, payload: ScheduleWrite) -> MaintenanceSchedule:
    if db.get(ServiceType, payload.service_type_id) is None:
        raise BadRequest(f"Unknown service_type_id: {payload.service_type_id}")

    existing = db.scalar(
        select(MaintenanceSchedule).where(
            MaintenanceSchedule.asset_id == asset.id,
            MaintenanceSchedule.service_type_id == payload.service_type_id,
            MaintenanceSchedule.active.is_(True),
        )
    )
    if existing is not None:
        raise Conflict(
            f"An active schedule for that service type already exists (id {existing.id})"
        )

    schedule = MaintenanceSchedule(
        asset_id=asset.id,
        service_type_id=payload.service_type_id,
        interval_meter=payload.interval_meter,
        interval_days=payload.interval_days,
        due_rule=payload.due_rule,
        last_performed_date=payload.last_performed_date,
        last_performed_meter_reading=payload.last_performed_meter_reading,
        active=True,
    )
    db.add(schedule)
    db.flush()

    # A newly added schedule may already have matching history behind it.
    relink_schedule(db, schedule)

    db.commit()
    db.refresh(schedule)
    return schedule


def build_schedule_read(
    schedule: MaintenanceSchedule, *, today: date | None = None
) -> ScheduleRead:
    computed = compute_due(
        schedule,
        current_meter_reading=schedule.asset.current_meter_reading,
        today=today,
    )
    return ScheduleRead(
        id=schedule.id,
        asset_id=schedule.asset_id,
        service_type=ServiceTypeRead.model_validate(schedule.service_type),
        interval_meter=schedule.interval_meter,
        interval_days=schedule.interval_days,
        due_rule=schedule.due_rule,
        active=schedule.active,
        last_performed_record_id=schedule.last_performed_record_id,
        manual_link=schedule.manual_link,
        last_performed_date=computed.last_performed_date,
        last_performed_meter_reading=computed.last_performed_meter_reading,
        next_due_meter_reading=computed.next_due_meter_reading,
        next_due_date=computed.next_due_date,
        status=computed.status,
        meter_remaining=computed.meter_remaining,
        days_remaining=computed.days_remaining,
        created_at=schedule.created_at,
        updated_at=schedule.updated_at,
    )


def update_schedule(
    db: Session, schedule: MaintenanceSchedule, fields: dict[str, object]
) -> MaintenanceSchedule:
    # PATCH is partial, so the rule has to be checked against the merged result
    # rather than against the payload alone.
    try:
        validate_intervals_against_due_rule(
            fields.get("due_rule", schedule.due_rule),  # type: ignore[arg-type]
            fields.get("interval_meter", schedule.interval_meter),  # type: ignore[arg-type]
            fields.get("interval_days", schedule.interval_days),  # type: ignore[arg-type]
        )
    except ValueError as exc:
        raise UnprocessableEntity(str(exc)) from exc

    reactivating = fields.get("active") is True and not schedule.active
    if reactivating:
        clash = db.scalar(
            select(MaintenanceSchedule).where(
                MaintenanceSchedule.asset_id == schedule.asset_id,
                MaintenanceSchedule.service_type_id == schedule.service_type_id,
                MaintenanceSchedule.active.is_(True),
                MaintenanceSchedule.id != schedule.id,
            )
        )
        if clash is not None:
            raise Conflict(f"Another active schedule for that service type exists (id {clash.id})")

    relinking = "last_performed_record_id" in fields
    if relinking:
        _validate_manual_link(db, schedule, fields["last_performed_record_id"])
        # Setting a record by hand pins it; clearing it hands control back to
        # auto-linking, which then re-derives the answer below.
        fields["manual_link"] = fields["last_performed_record_id"] is not None

    for key, value in fields.items():
        setattr(schedule, key, value)

    if relinking and not schedule.manual_link:
        relink_schedule(db, schedule)

    db.commit()
    db.refresh(schedule)
    return schedule


def _validate_manual_link(db: Session, schedule: MaintenanceSchedule, record_id: object) -> None:
    """Allow the §4.5 manual override, but only to a record on the same asset."""
    if record_id is None:
        return
    record = db.get(MaintenanceRecord, record_id)
    if record is None:
        raise BadRequest(f"Unknown record id: {record_id}")
    if record.asset_id != schedule.asset_id:
        raise BadRequest("Cannot link a schedule to a record belonging to another asset")


def deactivate_schedule(db: Session, schedule: MaintenanceSchedule) -> None:
    schedule.active = False
    db.commit()


def latest_matching_record(
    db: Session, *, asset_id: int, service_type_id: int
) -> MaintenanceRecord | None:
    return db.scalar(
        select(MaintenanceRecord)
        .where(
            MaintenanceRecord.asset_id == asset_id,
            MaintenanceRecord.service_type_id == service_type_id,
        )
        .order_by(MaintenanceRecord.service_date.desc(), MaintenanceRecord.id.desc())
        .limit(1)
    )


def relink_schedule(db: Session, schedule: MaintenanceSchedule) -> None:
    if schedule.manual_link:
        return
    latest = latest_matching_record(
        db, asset_id=schedule.asset_id, service_type_id=schedule.service_type_id
    )
    schedule.last_performed_record_id = latest.id if latest is not None else None


def relink_for(db: Session, *, asset_id: int, service_type_ids: set[int]) -> None:
    """Re-run auto-linking for the schedules affected by a record write.

    Recomputing from scratch rather than patching in place means create, edit,
    service-type change, and delete all reduce to the same operation.
    """
    if not service_type_ids:
        return
    schedules = db.scalars(
        select(MaintenanceSchedule).where(
            MaintenanceSchedule.asset_id == asset_id,
            MaintenanceSchedule.service_type_id.in_(service_type_ids),
            MaintenanceSchedule.active.is_(True),
        )
    ).all()
    for schedule in schedules:
        relink_schedule(db, schedule)
