from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, AssetType, MeterUnit, User


def test_server_generated_timestamps_are_utc_aware(db: Session) -> None:
    """Naive timestamps would be read as local time by the browser (§3 audit trail)."""
    db.add(User(username="tz", password_hash="x", display_name="TZ"))
    db.commit()
    db.expire_all()

    user = db.scalar(select(User))
    assert user is not None
    assert user.created_at.tzinfo is not None
    assert user.created_at.utcoffset() == timedelta(0)

    # Sanity check that the stored instant is actually now, not shifted by an offset.
    assert abs((datetime.now(UTC) - user.created_at).total_seconds()) < 120


def test_explicit_aware_timestamp_round_trips_as_utc(db: Session) -> None:
    chicago = timezone(timedelta(hours=-5))
    written = datetime(2026, 3, 1, 9, 30, tzinfo=chicago)

    asset = Asset(
        type=AssetType.car,
        name="Timestamped",
        current_meter_reading=1,
        meter_unit=MeterUnit.miles,
        created_at=written,
        updated_at=written,
    )
    db.add(asset)
    db.commit()
    db.expire_all()

    stored = db.scalar(select(Asset))
    assert stored is not None
    assert stored.created_at == written
    assert stored.created_at.utcoffset() == timedelta(0)
    assert stored.created_at.hour == 14
