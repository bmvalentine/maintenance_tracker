from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MaintenanceRecord, ServiceType

PILOT = {
    "name": "Barry's Pilot",
    "current_meter_reading": 90_000,
    "car_details": {"year": 2015, "make": "Honda", "model": "Pilot"},
}


@pytest.fixture
def car(auth_client: TestClient, service_types: None) -> dict:
    return auth_client.post("/api/assets", json=PILOT).json()


def st_id(db: Session, key: str) -> int:
    service_type = db.scalar(select(ServiceType).where(ServiceType.key == key))
    assert service_type is not None
    return service_type.id


def oil_change(db: Session, **overrides: object) -> dict:
    payload = {
        "service_date": "2026-06-01",
        "meter_reading": 91_000,
        "service_type_id": st_id(db, "engine_oil_and_filter"),
        "provider": "DIY",
        "coverage_type": "out_of_pocket",
        "total_cost": "62.45",
    }
    payload.update(overrides)  # type: ignore[arg-type]
    return payload


class TestCreate:
    def test_creates_a_record_with_nested_detail(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        response = auth_client.post(f"/api/assets/{car['id']}/records", json=oil_change(db))
        assert response.status_code == 201, response.text
        body = response.json()

        assert body["asset_id"] == car["id"]
        assert body["total_cost"] == "62.45"
        assert body["service_type"]["key"] == "engine_oil_and_filter"
        assert body["created_by"]["display_name"] == "Barry"

    def test_cost_round_trips_exactly(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        body = auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, total_cost="1234.56")
        ).json()
        assert Decimal(body["total_cost"]) == Decimal("1234.56")

    def test_zero_cost_is_valid_for_warranty_work(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        body = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json=oil_change(
                db,
                coverage_type="recall",
                total_cost="0.00",
                campaign_or_ro_number="24V-123",
            ),
        ).json()
        assert body["coverage_type"] == "recall"
        assert body["total_cost"] == "0.00"
        assert body["campaign_or_ro_number"] == "24V-123"

    def test_coverage_defaults_to_out_of_pocket(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        payload = oil_change(db)
        del payload["coverage_type"]
        body = auth_client.post(f"/api/assets/{car['id']}/records", json=payload).json()
        assert body["coverage_type"] == "out_of_pocket"

    def test_service_type_and_coverage_type_are_independent(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        """§4.4 design rule: a brake job can be covered by a recall."""
        body = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json=oil_change(db, service_type_id=st_id(db, "brake_service"), coverage_type="recall"),
        ).json()
        assert body["service_type"]["key"] == "brake_service"
        assert body["coverage_type"] == "recall"

    def test_meter_reading_required_for_cars(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        payload = oil_change(db)
        del payload["meter_reading"]
        response = auth_client.post(f"/api/assets/{car['id']}/records", json=payload)
        assert response.status_code == 400
        assert "meter_reading is required" in response.text

    def test_negative_cost_rejected(self, auth_client: TestClient, car: dict, db: Session) -> None:
        response = auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, total_cost="-5.00")
        )
        assert response.status_code == 422

    def test_unknown_service_type_rejected(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        response = auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, service_type_id=9999)
        )
        assert response.status_code == 400

    def test_unknown_asset_is_404(
        self, auth_client: TestClient, service_types: None, db: Session
    ) -> None:
        assert auth_client.post("/api/assets/999/records", json=oil_change(db)).status_code == 404

    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.post("/api/assets/1/records", json={}).status_code == 401


class TestMeterRollUp:
    def test_higher_reading_raises_the_asset_meter(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, meter_reading=95_000)
        )
        assert auth_client.get(f"/api/assets/{car['id']}").json()["current_meter_reading"] == 95_000

    def test_backdated_lower_reading_does_not_lower_it(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        """Decision 14: entering an old receipt must not roll the odometer back."""
        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json=oil_change(db, service_date="2024-01-01", meter_reading=40_000),
        )
        assert auth_client.get(f"/api/assets/{car['id']}").json()["current_meter_reading"] == 90_000

    def test_editing_a_record_upward_raises_the_meter(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        record = auth_client.post(f"/api/assets/{car['id']}/records", json=oil_change(db)).json()
        auth_client.patch(f"/api/records/{record['id']}", json={"meter_reading": 99_000})
        assert auth_client.get(f"/api/assets/{car['id']}").json()["current_meter_reading"] == 99_000

    def test_deleting_a_record_leaves_the_meter_alone(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        """The meter is a high-water mark; standalone readings have no backing record."""
        record = auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, meter_reading=95_000)
        ).json()
        auth_client.delete(f"/api/records/{record['id']}")
        assert auth_client.get(f"/api/assets/{car['id']}").json()["current_meter_reading"] == 95_000


class TestListing:
    def test_newest_first(self, auth_client: TestClient, car: dict, db: Session) -> None:
        for day in ("2026-01-05", "2026-03-05", "2026-02-05"):
            auth_client.post(
                f"/api/assets/{car['id']}/records", json=oil_change(db, service_date=day)
            )
        dates = [
            r["service_date"] for r in auth_client.get(f"/api/assets/{car['id']}/records").json()
        ]
        assert dates == ["2026-03-05", "2026-02-05", "2026-01-05"]

    def test_filters(self, auth_client: TestClient, car: dict, db: Session) -> None:
        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json=oil_change(db, service_date="2026-01-10", coverage_type="out_of_pocket"),
        )
        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json=oil_change(
                db,
                service_date="2026-05-10",
                service_type_id=st_id(db, "brake_service"),
                coverage_type="recall",
                total_cost="0.00",
            ),
        )

        base = f"/api/assets/{car['id']}/records"
        assert len(auth_client.get(f"{base}?coverage_type=recall").json()) == 1
        assert len(auth_client.get(f"{base}?start_date=2026-03-01").json()) == 1
        assert len(auth_client.get(f"{base}?end_date=2026-03-01").json()) == 1
        assert (
            len(
                auth_client.get(
                    f"{base}?service_type_id={st_id(db, 'engine_oil_and_filter')}"
                ).json()
            )
            == 1
        )

    def test_records_are_scoped_to_their_asset(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        other = auth_client.post(
            "/api/assets",
            json={"name": "CR-V", "car_details": {"year": 2026, "make": "Honda", "model": "CR-V"}},
        ).json()
        auth_client.post(f"/api/assets/{car['id']}/records", json=oil_change(db))

        assert len(auth_client.get(f"/api/assets/{car['id']}/records").json()) == 1
        assert auth_client.get(f"/api/assets/{other['id']}/records").json() == []

    def test_pagination(self, auth_client: TestClient, car: dict, db: Session) -> None:
        for day in range(1, 6):
            auth_client.post(
                f"/api/assets/{car['id']}/records",
                json=oil_change(db, service_date=f"2026-01-0{day}"),
            )
        page = auth_client.get(f"/api/assets/{car['id']}/records?limit=2&offset=1").json()
        assert [r["service_date"] for r in page] == ["2026-01-04", "2026-01-03"]


class TestUpdateAndDelete:
    def test_patch_changes_only_supplied_fields(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        record = auth_client.post(
            f"/api/assets/{car['id']}/records", json=oil_change(db, notes="synthetic")
        ).json()
        updated = auth_client.patch(
            f"/api/records/{record['id']}", json={"total_cost": "70.00"}
        ).json()
        assert updated["total_cost"] == "70.00"
        assert updated["notes"] == "synthetic"
        assert updated["provider"] == "DIY"

    def test_patch_does_not_reassign_authorship(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        record = auth_client.post(f"/api/assets/{car['id']}/records", json=oil_change(db)).json()
        updated = auth_client.patch(f"/api/records/{record['id']}", json={"notes": "edited"}).json()
        assert updated["created_by"]["id"] == record["created_by"]["id"]

    def test_delete_removes_the_record(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        record = auth_client.post(f"/api/assets/{car['id']}/records", json=oil_change(db)).json()
        assert auth_client.delete(f"/api/records/{record['id']}").status_code == 204
        assert auth_client.get(f"/api/records/{record['id']}").status_code == 404
        assert db.scalar(select(MaintenanceRecord)) is None

    def test_unknown_record_is_404(self, auth_client: TestClient) -> None:
        assert auth_client.get("/api/records/999").status_code == 404
        assert auth_client.patch("/api/records/999", json={"notes": "x"}).status_code == 404
        assert auth_client.delete("/api/records/999").status_code == 404
