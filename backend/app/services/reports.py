from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Integer, func, select, type_coerce
from sqlalchemy.orm import Session

from app.core.errors import BadRequest
from app.models import Asset, CoverageType, MaintenanceRecord
from app.schemas.asset import AssetRead
from app.schemas.report import AssetSpend, SpendReport

ZERO = Decimal("0.00")


def _totals_by_asset(
    db: Session, *, start_date: date | None, end_date: date | None
) -> dict[int, tuple[Decimal, int]]:
    """Out-of-pocket cents and record count per asset, for the given window.

    ``total_cost`` is a Money column storing integer cents. Coercing it back to
    Integer for the aggregate keeps the sum in cents and makes the single
    conversion to Decimal explicit, rather than depending on whether the custom
    type's result processing survives being wrapped in SUM.
    """
    cents = func.sum(type_coerce(MaintenanceRecord.total_cost, Integer))

    stmt = (
        select(MaintenanceRecord.asset_id, cents, func.count(MaintenanceRecord.id))
        # Warranty, recall and goodwill work stays visible in history but is not
        # money we spent, so it is excluded from the total (§5.2).
        .where(MaintenanceRecord.coverage_type == CoverageType.out_of_pocket)
        .group_by(MaintenanceRecord.asset_id)
    )
    if start_date is not None:
        stmt = stmt.where(MaintenanceRecord.service_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(MaintenanceRecord.service_date <= end_date)

    return {
        asset_id: ((Decimal(total_cents or 0) / 100).quantize(ZERO), count)
        for asset_id, total_cents, count in db.execute(stmt)
    }


def build_spend_report(
    db: Session, *, start_date: date | None = None, end_date: date | None = None
) -> SpendReport:
    if start_date and end_date and start_date > end_date:
        raise BadRequest("start_date must be on or before end_date")

    by_asset = _totals_by_asset(db, start_date=start_date, end_date=end_date)

    # Active cars are listed even when they cost nothing, since "this one cost
    # nothing this year" is an answer. An archived car only appears if it
    # actually has spend in the window, rather than padding the report forever.
    assets = db.scalars(
        select(Asset)
        .where(Asset.active.is_(True) | Asset.id.in_(by_asset.keys() or {0}))
        .order_by(Asset.name)
    ).unique()

    rows = [
        AssetSpend(
            asset=AssetRead.model_validate(asset),
            total=by_asset.get(asset.id, (ZERO, 0))[0],
            record_count=by_asset.get(asset.id, (ZERO, 0))[1],
        )
        for asset in assets
    ]

    # Biggest spender first; the point of the report is where the money went.
    rows.sort(key=lambda row: (-row.total, row.asset.name))

    return SpendReport(
        start_date=start_date,
        end_date=end_date,
        total=sum((row.total for row in rows), ZERO),
        record_count=sum(row.record_count for row in rows),
        assets=rows,
    )
