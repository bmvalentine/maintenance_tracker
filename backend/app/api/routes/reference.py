"""Read-only vocabulary the UI needs to render pickers and prefill forms."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.errors import Conflict, NotFound
from app.models import AssetType, ServiceType
from app.schemas.schedule import ScheduleTemplateRead
from app.schemas.service_type import (
    ServiceTypeCreate,
    ServiceTypeRead,
    ServiceTypeUpdate,
)
from app.services import assets as asset_service

router = APIRouter(tags=["reference"])


@router.get("/service-types", response_model=list[ServiceTypeRead])
def list_service_types(
    current_user: CurrentUser,
    db: DbSession,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[ServiceTypeRead]:
    stmt = select(ServiceType).order_by(ServiceType.sort_order, ServiceType.label)
    if not include_inactive:
        stmt = stmt.where(ServiceType.active.is_(True))
    return [ServiceTypeRead.model_validate(st) for st in db.scalars(stmt)]


@router.post("/service-types", response_model=ServiceTypeRead, status_code=status.HTTP_201_CREATED)
def create_service_type(
    payload: ServiceTypeCreate, current_user: CurrentUser, db: DbSession
) -> ServiceTypeRead:
    """Add a custom service type. §4.7's user-extensible vocabulary."""
    service_type = ServiceType(
        key=payload.key,
        label=payload.label,
        is_builtin=False,
        active=True,
        sort_order=payload.sort_order,
    )
    db.add(service_type)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict(f"A service type with key {payload.key!r} already exists") from exc
    db.refresh(service_type)
    return ServiceTypeRead.model_validate(service_type)


@router.patch("/service-types/{service_type_id}", response_model=ServiceTypeRead)
def update_service_type(
    service_type_id: int,
    payload: ServiceTypeUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> ServiceTypeRead:
    service_type = db.get(ServiceType, service_type_id)
    if service_type is None:
        raise NotFound("Service type", service_type_id)

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(service_type, key, value)

    db.commit()
    db.refresh(service_type)
    return ServiceTypeRead.model_validate(service_type)


@router.get("/schedule-templates", response_model=list[ScheduleTemplateRead])
def list_schedule_templates(
    current_user: CurrentUser,
    db: DbSession,
    asset_type: Annotated[AssetType, Query()] = AssetType.car,
) -> list[ScheduleTemplateRead]:
    """Defaults the Add-asset form prefills with (§7). Editable before saving."""
    return asset_service.default_schedule_templates(db, asset_type)
