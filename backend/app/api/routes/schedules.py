from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.core.errors import BadRequest
from app.schemas.record import RecordCreate, RecordRead
from app.schemas.schedule import (
    ScheduleComplete,
    ScheduleRead,
    ScheduleUpdate,
    ScheduleWrite,
)
from app.services import assets as asset_service
from app.services import records as record_service
from app.services import schedules as schedule_service

asset_router = APIRouter(prefix="/assets/{asset_id}/schedules", tags=["schedules"])
router = APIRouter(prefix="/schedules", tags=["schedules"])


@asset_router.get("", response_model=list[ScheduleRead])
def list_asset_schedules(
    asset_id: int,
    current_user: CurrentUser,
    db: DbSession,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[ScheduleRead]:
    asset_service.get_asset(db, asset_id)
    schedules = schedule_service.list_schedules(
        db, asset_id=asset_id, include_inactive=include_inactive
    )
    return [schedule_service.build_schedule_read(s) for s in schedules]


@asset_router.post("", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
def create_schedule(
    asset_id: int, payload: ScheduleWrite, current_user: CurrentUser, db: DbSession
) -> ScheduleRead:
    asset = asset_service.get_asset(db, asset_id)
    schedule = schedule_service.create_schedule(db, asset=asset, payload=payload)
    return schedule_service.build_schedule_read(schedule)


@router.get("/{schedule_id}", response_model=ScheduleRead)
def get_schedule(schedule_id: int, current_user: CurrentUser, db: DbSession) -> ScheduleRead:
    return schedule_service.build_schedule_read(schedule_service.get_schedule(db, schedule_id))


@router.patch("/{schedule_id}", response_model=ScheduleRead)
def update_schedule(
    schedule_id: int, payload: ScheduleUpdate, current_user: CurrentUser, db: DbSession
) -> ScheduleRead:
    schedule = schedule_service.get_schedule(db, schedule_id)
    fields = payload.model_dump(exclude_unset=True)
    updated = schedule_service.update_schedule(db, schedule, fields)
    return schedule_service.build_schedule_read(updated)


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_schedule(schedule_id: int, current_user: CurrentUser, db: DbSession) -> None:
    """Soft delete. History is untouched; PATCH active=true to restore."""
    schedule_service.deactivate_schedule(db, schedule_service.get_schedule(db, schedule_id))


@router.post("/{schedule_id}/complete", response_model=RecordRead, status_code=201)
def complete_schedule(
    schedule_id: int, payload: ScheduleComplete, current_user: CurrentUser, db: DbSession
) -> RecordRead:
    """Mark a schedule done by logging a history record for it (§7 screen 5).

    The new record carries the schedule's own service type, so ordinary
    auto-linking picks it up as the new "last performed".
    """
    schedule = schedule_service.get_schedule(db, schedule_id)
    if not schedule.active:
        raise BadRequest("Cannot complete an inactive schedule")

    record = record_service.create_record(
        db,
        asset=schedule.asset,
        payload=RecordCreate(
            service_date=payload.service_date,
            meter_reading=payload.meter_reading,
            service_type_id=schedule.service_type_id,
            provider=payload.provider,
            coverage_type=payload.coverage_type,
            total_cost=payload.total_cost,
            campaign_or_ro_number=payload.campaign_or_ro_number,
            notes=payload.notes,
        ),
        created_by=current_user,
    )
    return RecordRead.model_validate(record)
