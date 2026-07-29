from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.models import ScheduleStatus
from app.schemas.asset import AssetRead
from app.schemas.schedule import ScheduleRead


class StatusCounts(BaseModel):
    ok: int = 0
    due_soon: int = 0
    overdue: int = 0
    unknown: int = 0


class AssetDashboard(BaseModel):
    """One card on the dashboard (§7 screen 1)."""

    asset: AssetRead
    # The worst status among this car's active schedules.
    status: ScheduleStatus
    counts: StatusCounts
    # Only the schedules that want the user's attention, worst first. Schedules
    # that are simply ok are represented by the counts rather than listed, since
    # the point of the card is what needs doing.
    attention: list[ScheduleRead]


class DashboardRead(BaseModel):
    # The date the due calculations were made against, so the client never has to
    # guess whether "overdue" was computed in its own timezone or the server's.
    generated_on: date
    totals: StatusCounts
    assets: list[AssetDashboard]
