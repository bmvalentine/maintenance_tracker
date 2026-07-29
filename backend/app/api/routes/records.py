from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.models import CoverageType
from app.schemas.record import RecordCreate, RecordRead, RecordUpdate
from app.services import assets as asset_service
from app.services import records as record_service

# Nested under an asset for listing and creation, flat for editing a known record,
# matching the route shapes in §6.
asset_router = APIRouter(prefix="/assets/{asset_id}/records", tags=["records"])
router = APIRouter(prefix="/records", tags=["records"])


@asset_router.get("", response_model=list[RecordRead])
def list_asset_records(
    asset_id: int,
    current_user: CurrentUser,
    db: DbSession,
    service_type_id: Annotated[int | None, Query()] = None,
    coverage_type: Annotated[CoverageType | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1, le=500)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[RecordRead]:
    asset_service.get_asset(db, asset_id)
    records = record_service.list_records(
        db,
        asset_id=asset_id,
        service_type_id=service_type_id,
        coverage_type=coverage_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return [RecordRead.model_validate(r) for r in records]


@asset_router.post("", response_model=RecordRead, status_code=status.HTTP_201_CREATED)
def create_record(
    asset_id: int, payload: RecordCreate, current_user: CurrentUser, db: DbSession
) -> RecordRead:
    asset = asset_service.get_asset(db, asset_id)
    record = record_service.create_record(db, asset=asset, payload=payload, created_by=current_user)
    return RecordRead.model_validate(record)


@router.get("/{record_id}", response_model=RecordRead)
def get_record(record_id: int, current_user: CurrentUser, db: DbSession) -> RecordRead:
    return RecordRead.model_validate(record_service.get_record(db, record_id))


@router.patch("/{record_id}", response_model=RecordRead)
def update_record(
    record_id: int, payload: RecordUpdate, current_user: CurrentUser, db: DbSession
) -> RecordRead:
    record = record_service.get_record(db, record_id)
    return RecordRead.model_validate(record_service.update_record(db, record, payload))


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(record_id: int, current_user: CurrentUser, db: DbSession) -> None:
    record_service.delete_record(db, record_service.get_record(db, record_id))
