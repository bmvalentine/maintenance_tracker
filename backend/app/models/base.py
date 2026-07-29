from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Enum as SAEnum
from sqlalchemy import MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.types import Money, UtcDateTime
from app.models.enums import AssetType, CoverageType, DueRule, MeterUnit

# Deterministic constraint names. Load-bearing, not cosmetic: SQLite cannot ALTER a
# constraint, so Alembic rewrites tables in batch mode and needs a name to reference
# for every constraint it touches.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _enum(cls: type[StrEnum]) -> SAEnum:
    return SAEnum(
        cls,
        native_enum=False,
        # Defaults to False, which would leave the column an unvalidated VARCHAR.
        # Worth having since JSON import (§8) writes rows the API never validated.
        create_constraint=True,
        # values_callable persists the member *value*; SQLAlchemy otherwise persists
        # the member *name*, which would diverge silently if the two stopped matching.
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
        # Fixed width rather than derived from the longest current value, so adding
        # a longer member later is a CHECK change and not also a column-type change.
        length=32,
        name=cls.__name__.lower(),
    )


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    type_annotation_map = {
        Decimal: Money,
        datetime: UtcDateTime,
        AssetType: _enum(AssetType),
        MeterUnit: _enum(MeterUnit),
        CoverageType: _enum(CoverageType),
        DueRule: _enum(DueRule),
    }


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )
