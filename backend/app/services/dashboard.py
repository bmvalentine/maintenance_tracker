"""Aggregated due/overdue view across all active assets (§7 screen 1)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Asset, MaintenanceSchedule, ScheduleStatus
from app.schemas.asset import AssetRead
from app.schemas.dashboard import AssetDashboard, DashboardRead, StatusCounts
from app.schemas.schedule import ScheduleRead
from app.services.assets import list_assets
from app.services.schedules import SEVERITY_ORDER, build_schedule_read, worst_status

NEEDS_ATTENTION = tuple(s for s in SEVERITY_ORDER if s is not ScheduleStatus.ok)

_SEVERITY = {status: rank for rank, status in enumerate(SEVERITY_ORDER)}


def _sort_key(schedule: ScheduleRead) -> tuple[int, str]:
    return (_SEVERITY[schedule.status], schedule.service_type.label)


def build_dashboard(db: Session, *, today: date | None = None) -> DashboardRead:
    today = today or date.today()
    assets = list_assets(db)

    schedules_by_asset = _load_active_schedules(db, [a.id for a in assets])
    totals = StatusCounts()
    cards: list[AssetDashboard] = []

    for asset in assets:
        reads = [build_schedule_read(s, today=today) for s in schedules_by_asset.get(asset.id, [])]
        reads.sort(key=_sort_key)

        counts = StatusCounts()
        for read in reads:
            setattr(counts, read.status.value, getattr(counts, read.status.value) + 1)
            setattr(totals, read.status.value, getattr(totals, read.status.value) + 1)

        cards.append(
            AssetDashboard(
                asset=AssetRead.model_validate(asset),
                status=worst_status([r.status for r in reads]),
                counts=counts,
                attention=[r for r in reads if r.status in NEEDS_ATTENTION],
            )
        )

    # Cars needing attention float to the top; ties keep the alphabetical order
    # that list_assets already applied.
    cards.sort(key=lambda card: _SEVERITY[card.status])

    return DashboardRead(generated_on=today, totals=totals, assets=cards)


def _load_active_schedules(
    db: Session, asset_ids: list[int]
) -> dict[int, list[MaintenanceSchedule]]:
    """Fetch every asset's schedules in one query rather than one query per car."""
    if not asset_ids:
        return {}

    rows = db.scalars(
        select(MaintenanceSchedule)
        .where(
            MaintenanceSchedule.asset_id.in_(asset_ids),
            MaintenanceSchedule.active.is_(True),
        )
        # build_schedule_read reads schedule.asset for the current meter. The
        # assets are already in the session from list_assets, so the many-to-one
        # resolves from the identity map; this makes that independent of load
        # order instead of relying on it.
        .options(joinedload(MaintenanceSchedule.asset).joinedload(Asset.car_details))
        .order_by(MaintenanceSchedule.id)
    ).unique()

    grouped: dict[int, list[MaintenanceSchedule]] = defaultdict(list)
    for schedule in rows:
        grouped[schedule.asset_id].append(schedule)
    return grouped
