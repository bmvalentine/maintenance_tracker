"""CSV export of maintenance history (§8).

Unlike the JSON backup this is human-facing and never re-imported, so the
headers are friendly rather than schema-accurate: a car's meter is labelled
"Odometer (mi)" because for a car that is what it is.
"""

from __future__ import annotations

import csv
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Asset, MaintenanceRecord

HEADERS = (
    "Car",
    "Date",
    "Service",
    "Odometer (mi)",
    "Provider",
    "Coverage",
    "Cost (USD)",
    "Campaign/RO #",
    "Notes",
    "Logged by",
)

COVERAGE_LABELS = {
    "out_of_pocket": "Out of pocket",
    "manufacturer_warranty": "Manufacturer warranty",
    "recall": "Recall",
    "goodwill": "Goodwill",
    "other": "Other",
}


def records_csv(db: Session) -> str:
    records = db.scalars(
        select(MaintenanceRecord)
        .options(joinedload(MaintenanceRecord.asset))
        .join(Asset)
        # Grouped by car, then chronological, which is how someone reads a
        # service history rather than how the database happens to store it.
        .order_by(Asset.name, MaintenanceRecord.service_date, MaintenanceRecord.id)
    ).unique()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)

    for record in records:
        writer.writerow(
            (
                record.asset.name,
                record.service_date.isoformat(),
                record.service_type.label,
                record.meter_reading if record.meter_reading is not None else "",
                record.provider or "",
                COVERAGE_LABELS.get(record.coverage_type.value, record.coverage_type.value),
                f"{record.total_cost:.2f}",
                record.campaign_or_ro_number or "",
                record.notes or "",
                record.created_by.display_name,
            )
        )

    return buffer.getvalue()
