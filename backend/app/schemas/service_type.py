from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel

SLUG = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")


class ServiceTypeRead(ORMModel):
    id: int
    key: str
    label: str
    is_builtin: bool
    active: bool
    sort_order: int


class ServiceTypeCreate(BaseModel):
    key: str = Field(min_length=1, max_length=60)
    label: str = Field(min_length=1, max_length=120)
    sort_order: int = 500

    @field_validator("key", mode="before")
    @classmethod
    def _normalize_key(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        # Keys are matched by equality during auto-linking, so they are normalized
        # to a single canonical form rather than trusted as typed.
        return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")

    @field_validator("key")
    @classmethod
    def _validate_key(cls, value: str) -> str:
        if not SLUG.match(value):
            raise ValueError("key must be lowercase words separated by underscores")
        return value


class ServiceTypeUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    active: bool | None = None
    sort_order: int | None = None

    # key is immutable: records and schedules match on it, and renaming would
    # silently re-point existing history.
