"""Backup, restore, and CSV export (§8)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request, Response

from app.api.deps import CurrentUser, DbSession
from app.config import get_settings
from app.services import backup as backup_service
from app.services import csv_export

router = APIRouter(tags=["transfer"])


def _download_name(stem: str, suffix: str) -> str:
    return f"{stem}-{datetime.now(UTC).strftime('%Y%m%d')}.{suffix}"


@router.get("/export/backup")
def export_backup(current_user: CurrentUser, db: DbSession) -> Response:
    """Full JSON export, including password hashes. Treat it like the database."""
    payload = backup_service.build_backup(db)
    filename = _download_name("maintenance-backup", "json")
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"content-disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/csv/records")
def export_records_csv(current_user: CurrentUser, db: DbSession) -> Response:
    """Maintenance history as a spreadsheet-friendly CSV."""
    filename = _download_name("maintenance-history", "csv")
    return Response(
        content=csv_export.records_csv(db),
        media_type="text/csv; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/import/backup")
def import_backup(
    payload: dict[str, Any], request: Request, current_user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    """Replace all data with the uploaded backup (§8).

    Current data is snapshotted to a timestamped file first, so an import that
    turns out to be the wrong file is recoverable.
    """
    settings = get_settings()
    counts = backup_service.restore_backup(db, payload, snapshot_dir=settings.backups_dir)

    # The restored user table almost certainly renumbered accounts, so the
    # caller's session no longer identifies anyone. Clearing it forces a fresh
    # sign-in instead of leaving them pointed at whoever now holds that id.
    request.session.clear()

    return {"restored": counts}
