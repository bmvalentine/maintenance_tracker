from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.asset import AssetCreate, AssetRead, AssetUpdate, MeterReadingUpdate
from app.services import assets as asset_service

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("", response_model=list[AssetRead])
def list_assets(
    current_user: CurrentUser,
    db: DbSession,
    include_archived: Annotated[bool, Query()] = False,
) -> list[AssetRead]:
    assets = asset_service.list_assets(db, include_archived=include_archived)
    return [AssetRead.model_validate(a) for a in assets]


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, current_user: CurrentUser, db: DbSession) -> AssetRead:
    asset = asset_service.create_asset(db, payload)
    return AssetRead.model_validate(asset)


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, current_user: CurrentUser, db: DbSession) -> AssetRead:
    return AssetRead.model_validate(asset_service.get_asset(db, asset_id))


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: int, payload: AssetUpdate, current_user: CurrentUser, db: DbSession
) -> AssetRead:
    asset = asset_service.get_asset(db, asset_id)
    return AssetRead.model_validate(asset_service.update_asset(db, asset, payload))


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_asset(asset_id: int, current_user: CurrentUser, db: DbSession) -> None:
    """Soft delete. Set active=true via PATCH to restore."""
    asset_service.archive_asset(db, asset_service.get_asset(db, asset_id))


@router.post("/{asset_id}/meter-reading", response_model=AssetRead)
def update_meter_reading(
    asset_id: int, payload: MeterReadingUpdate, current_user: CurrentUser, db: DbSession
) -> AssetRead:
    asset = asset_service.get_asset(db, asset_id)
    updated = asset_service.set_meter_reading(
        db, asset, payload.reading, allow_decrease=payload.allow_decrease
    )
    return AssetRead.model_validate(updated)
