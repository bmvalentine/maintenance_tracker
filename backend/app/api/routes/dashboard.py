from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.dashboard import DashboardRead
from app.services import dashboard as dashboard_service

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardRead)
def get_dashboard(current_user: CurrentUser, db: DbSession) -> DashboardRead:
    """Due and overdue work across every active asset, worst first."""
    return dashboard_service.build_dashboard(db)
