from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.report import SpendReport
from app.services import reports as report_service

router = APIRouter(tags=["reports"])


@router.get("/reports/spend", response_model=SpendReport)
def spend_report(
    current_user: CurrentUser,
    db: DbSession,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> SpendReport:
    """Out-of-pocket totals per car (§5.2). Omit both dates for all time."""
    return report_service.build_spend_report(db, start_date=start_date, end_date=end_date)
