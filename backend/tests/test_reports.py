from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ServiceType


def st_id(db: Session, key: str) -> int:
    service_type = db.scalar(select(ServiceType).where(ServiceType.key == key))
    assert service_type is not None
    return service_type.id


def make_car(client: TestClient, name: str) -> dict:
    response = client.post(
        "/api/assets",
        json={
            "name": name,
            "current_meter_reading": 90_000,
            "schedules": [],
            "car_details": {"year": 2015, "make": "Honda", "model": name},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def log(
    client: TestClient,
    db: Session,
    asset_id: int,
    *,
    date: str,
    cost: str,
    coverage: str = "out_of_pocket",
) -> dict:
    response = client.post(
        f"/api/assets/{asset_id}/records",
        json={
            "service_date": date,
            "meter_reading": 90_000,
            "service_type_id": st_id(db, "engine_oil_and_filter"),
            "coverage_type": coverage,
            "total_cost": cost,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def api(auth_client: TestClient, service_types: None) -> TestClient:
    return auth_client


class TestSpendReport:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/reports/spend").status_code == 401

    def test_empty_when_no_assets(self, api: TestClient) -> None:
        body = api.get("/api/reports/spend").json()
        assert body["assets"] == []
        assert body["total"] == "0.00"
        assert body["record_count"] == 0

    def test_sums_out_of_pocket_per_car(self, api: TestClient, db: Session) -> None:
        pilot = make_car(api, "Pilot")
        crv = make_car(api, "CR-V")
        log(api, db, pilot["id"], date="2026-01-10", cost="89.99")
        log(api, db, pilot["id"], date="2026-02-10", cost="10.01")
        log(api, db, crv["id"], date="2026-01-15", cost="45.50")

        body = api.get("/api/reports/spend").json()
        totals = {row["asset"]["name"]: row["total"] for row in body["assets"]}

        assert totals == {"Pilot": "100.00", "CR-V": "45.50"}
        assert body["total"] == "145.50"
        assert body["record_count"] == 3

    def test_cents_survive_the_sum(self, api: TestClient, db: Session) -> None:
        """Money is stored as integer cents; a bad SUM would be off by 100x."""
        car = make_car(api, "Pilot")
        log(api, db, car["id"], date="2026-01-10", cost="0.01")
        log(api, db, car["id"], date="2026-01-11", cost="0.02")

        body = api.get("/api/reports/spend").json()
        assert body["total"] == "0.03"

    def test_covered_work_is_excluded_but_history_keeps_it(
        self, api: TestClient, db: Session
    ) -> None:
        car = make_car(api, "Pilot")
        log(api, db, car["id"], date="2026-01-10", cost="100.00")
        for coverage in ("manufacturer_warranty", "recall", "goodwill"):
            log(api, db, car["id"], date="2026-01-11", cost="500.00", coverage=coverage)

        body = api.get("/api/reports/spend").json()
        assert body["total"] == "100.00"
        assert body["record_count"] == 1

        # §5.2: excluded from spend, still visible in history.
        history = api.get(f"/api/assets/{car['id']}/records").json()
        assert len(history) == 4

    def test_other_coverage_is_also_excluded(self, api: TestClient, db: Session) -> None:
        car = make_car(api, "Pilot")
        log(api, db, car["id"], date="2026-01-10", cost="75.00", coverage="other")

        assert api.get("/api/reports/spend").json()["total"] == "0.00"

    def test_date_range_filters_inclusively(self, api: TestClient, db: Session) -> None:
        car = make_car(api, "Pilot")
        log(api, db, car["id"], date="2025-12-31", cost="1.00")
        log(api, db, car["id"], date="2026-01-01", cost="2.00")
        log(api, db, car["id"], date="2026-06-30", cost="4.00")
        log(api, db, car["id"], date="2026-07-01", cost="8.00")

        body = api.get(
            "/api/reports/spend", params={"start_date": "2026-01-01", "end_date": "2026-06-30"}
        ).json()

        assert body["total"] == "6.00"
        assert body["start_date"] == "2026-01-01"
        assert body["end_date"] == "2026-06-30"

    def test_open_ended_ranges(self, api: TestClient, db: Session) -> None:
        car = make_car(api, "Pilot")
        log(api, db, car["id"], date="2025-06-01", cost="10.00")
        log(api, db, car["id"], date="2026-06-01", cost="20.00")

        assert (
            api.get("/api/reports/spend", params={"start_date": "2026-01-01"}).json()["total"]
            == "20.00"
        )
        assert (
            api.get("/api/reports/spend", params={"end_date": "2025-12-31"}).json()["total"]
            == "10.00"
        )

    def test_backwards_range_is_rejected(self, api: TestClient) -> None:
        response = api.get(
            "/api/reports/spend", params={"start_date": "2026-06-01", "end_date": "2026-01-01"}
        )
        assert response.status_code == 400

    def test_active_car_with_no_spend_still_listed(self, api: TestClient) -> None:
        make_car(api, "Pilot")
        body = api.get("/api/reports/spend").json()

        assert [row["asset"]["name"] for row in body["assets"]] == ["Pilot"]
        assert body["assets"][0]["total"] == "0.00"
        assert body["assets"][0]["record_count"] == 0

    def test_archived_car_appears_only_when_it_has_spend(
        self, api: TestClient, db: Session
    ) -> None:
        car = make_car(api, "Pilot")
        empty = make_car(api, "CR-V")
        log(api, db, car["id"], date="2026-01-10", cost="30.00")
        api.delete(f"/api/assets/{car['id']}")
        api.delete(f"/api/assets/{empty['id']}")

        names = [row["asset"]["name"] for row in api.get("/api/reports/spend").json()["assets"]]
        assert names == ["Pilot"]

    def test_sorted_by_spend_descending(self, api: TestClient, db: Session) -> None:
        small = make_car(api, "A-car")
        large = make_car(api, "Z-car")
        log(api, db, small["id"], date="2026-01-10", cost="5.00")
        log(api, db, large["id"], date="2026-01-10", cost="500.00")

        names = [row["asset"]["name"] for row in api.get("/api/reports/spend").json()["assets"]]
        assert names == ["Z-car", "A-car"]
