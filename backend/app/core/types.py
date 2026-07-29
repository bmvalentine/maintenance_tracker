from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, Dialect, Integer
from sqlalchemy.types import TypeDecorator

CENTS = Decimal("0.01")


class Money(TypeDecorator[Decimal]):
    """USD amounts stored as integer cents.

    SQLite has no exact decimal type and round-trips NUMERIC through a float,
    which would quietly skew the out-of-pocket spend totals in §5.2.
    """

    impl = Integer
    cache_ok = True

    def process_bind_param(
        self, value: Decimal | int | str | float | None, dialect: Dialect
    ) -> int | None:
        if value is None:
            return None
        if isinstance(value, float):
            value = str(value)
        return int(Decimal(value).quantize(CENTS) * 100)

    def process_result_value(self, value: int | None, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        return (Decimal(value) / 100).quantize(CENTS)


class UtcDateTime(TypeDecorator[datetime]):
    """Timestamps that are always UTC-aware in Python.

    SQLite stores no offset, so a value written by ``CURRENT_TIMESTAMP`` (which is
    UTC) reads back naive and serializes without a ``Z``. A browser then parses it
    as local time and every "recorded at" is wrong by the UTC offset. Normalizing
    on the way in and out keeps that from ever reaching the API.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is not None:
            return value.astimezone(UTC)
        return value.replace(tzinfo=UTC)
