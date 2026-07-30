"""Facts about this install that the UI needs before anyone has signed in."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.config import get_settings

router = APIRouter(tags=["meta"])


class SystemInfo(BaseModel):
    # The data directory's name, e.g. "data" or "data-dev". Deliberately not the
    # full path: this endpoint answers before login, and the name is all the UI
    # needs to warn that you are on a scratch copy. The full path stays in the
    # server log.
    database_name: str
    is_default_database: bool


@router.get("/system", response_model=SystemInfo)
def system_info() -> SystemInfo:
    """Unauthenticated: the login screen shows this too, because a scratch
    database has its own accounts and an unexplained failed login is baffling."""
    settings = get_settings()
    return SystemInfo(
        database_name=settings.data_dir.resolve().name,
        is_default_database=settings.is_default_data_dir,
    )
