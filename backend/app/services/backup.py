"""Full-fidelity JSON backup and restore (§8).

The backup is machine-facing and round-trips through import, so it uses the real
schema field names and includes password hashes: a restore is meant to be a
genuine disaster recovery, and omitting hashes would lock both users out until
someone ran a CLI reset. That makes a backup file as sensitive as the database.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum as PyEnum
from pathlib import Path
from typing import Any

from sqlalchemy import Column, Date, DateTime, Enum, delete, insert, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest
from app.core.types import Money, UtcDateTime
from app.models import (
    Asset,
    Base,
    CarDetails,
    MaintenanceRecord,
    MaintenanceSchedule,
    ServiceType,
    User,
)

FORMAT = "maintenance-tracker-backup"
VERSION = 1

# Parents before children: this is insert order, and its reverse is delete order.
# Records precede schedules because a schedule may point at one.
TABLES: tuple[tuple[str, type[Base]], ...] = (
    ("users", User),
    ("service_types", ServiceType),
    ("assets", Asset),
    ("car_details", CarDetails),
    ("maintenance_records", MaintenanceRecord),
    ("maintenance_schedules", MaintenanceSchedule),
)


def _to_json(value: Any) -> Any:
    if isinstance(value, PyEnum):
        return value.value
    if isinstance(value, Decimal):
        # Kept as a string so the exact cents survive a trip through a JSON float.
        return str(value)
    # datetime must be tested before date; it is a subclass of it.
    if isinstance(value, datetime):
        stamp = value if value.tzinfo else value.replace(tzinfo=UTC)
        return stamp.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _from_json(column: Column[Any], value: Any) -> Any:
    """Rebuild a Python value from JSON using the column's declared type.

    Reading the type off the column rather than hard-coding a field list means a
    new column is handled correctly by both directions without touching this.
    """
    if value is None:
        return None

    kind = column.type
    if isinstance(kind, Enum) and kind.enum_class is not None:
        return kind.enum_class(value)
    if isinstance(kind, Money):
        return Decimal(str(value))
    if isinstance(kind, UtcDateTime | DateTime):
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if isinstance(kind, Date):
        return date.fromisoformat(str(value))
    return value


def build_backup(db: Session) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "format": FORMAT,
        "version": VERSION,
        "exported_at": _to_json(datetime.now(UTC)),
    }

    for key, model in TABLES:
        columns = model.__table__.columns
        rows = db.scalars(select(model).order_by(*model.__table__.primary_key.columns)).unique()
        payload[key] = [
            {column.name: _to_json(getattr(row, column.name)) for column in columns} for row in rows
        ]

    return payload


def write_snapshot(db: Session, directory: Path, *, prefix: str = "pre-import") -> Path:
    """Dump current data to a timestamped file, before something irreversible.

    The timestamp is only second-resolution, so a second import within the same
    second would land on the same name. Since the whole point of this file is to
    be the way back from the *previous* import, it is never overwritten.
    """
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    path = directory / f"{prefix}-{stamp}.json"
    attempt = 2
    while path.exists():
        path = directory / f"{prefix}-{stamp}-{attempt}.json"
        attempt += 1

    path.write_text(json.dumps(build_backup(db), indent=2), encoding="utf-8")
    return path


def _validate(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise BadRequest("Backup must be a JSON object")
    if payload.get("format") != FORMAT:
        raise BadRequest(f"Not a {FORMAT} file")
    if payload.get("version") != VERSION:
        raise BadRequest(
            f"Unsupported backup version {payload.get('version')!r}; expected {VERSION}"
        )

    for key, _model in TABLES:
        rows = payload.get(key)
        if rows is None:
            raise BadRequest(f"Backup is missing the '{key}' section")
        if not isinstance(rows, list):
            raise BadRequest(f"Backup section '{key}' must be a list")

    # A restore that wipes the only accounts would lock everyone out of the app
    # they were trying to recover.
    if not payload["users"]:
        raise BadRequest("Backup contains no users; restoring it would lock you out")

    return payload


def restore_backup(
    db: Session, payload: Any, *, snapshot_dir: Path | None = None
) -> dict[str, int]:
    """Replace all data with the backup's contents (§8: full restore, no merge).

    Everything happens in one transaction, so a failure part-way leaves the
    existing data untouched rather than half-replaced.
    """
    data = _validate(payload)

    if snapshot_dir is not None:
        write_snapshot(db, snapshot_dir)

    counts: dict[str, int] = {}
    try:
        for _key, model in reversed(TABLES):
            db.execute(delete(model))

        for key, model in TABLES:
            rows = data[key]
            counts[key] = len(rows)
            if not rows:
                continue

            columns = model.__table__.columns
            prepared = [
                {
                    column.name: _from_json(column, row.get(column.name))
                    for column in columns
                    if column.name in row
                }
                for row in rows
            ]
            db.execute(insert(model), prepared)

        db.commit()
    except BadRequest:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise BadRequest(f"Backup could not be restored: {exc}") from exc

    return counts
