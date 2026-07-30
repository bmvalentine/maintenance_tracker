from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.asset import AssetRead


class AssetSpend(BaseModel):
    """One car's out-of-pocket total for the requested window (§5.2)."""

    asset: AssetRead
    total: Decimal
    # How many records make up the total, so the UI can say "across 6 services"
    # rather than leaving a bare number to be taken on trust.
    record_count: int


class SpendReport(BaseModel):
    # Echoed back so the client can label the report with the window that was
    # actually applied rather than the one it believes it asked for.
    start_date: date | None
    end_date: date | None
    total: Decimal
    record_count: int
    assets: list[AssetSpend]
