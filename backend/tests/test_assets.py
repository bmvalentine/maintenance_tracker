from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Asset, MaintenanceSchedule, ServiceType
from app.seed import CAR_SCHEDULE_TEMPLATES

PILOT = {
    "name": "Barry's Pilot",
    "car_details": {"year": 2015, "make": "Honda", "model": "Pilot"},
}


def service_type_id(db: Session, key: str) -> int:
    st = db.scalar(select(ServiceType).where(ServiceType.key == key))
    assert st is not None
    return st.id


@pytest.fixture
def cars(auth_client: TestClient, service_types: None) -> TestClient:
    return auth_client


class TestAuthRequired:
    def test_every_asset_route_requires_a_session(self, client: TestClient) -> None:
        assert client.get("/api/assets").status_code == 401
        assert client.post("/api/assets", json=PILOT).status_code == 401
        assert client.get("/api/assets/1").status_code == 401
        assert client.patch("/api/assets/1", json={"name": "x"}).status_code == 401
        assert client.delete("/api/assets/1").status_code == 401
        assert client.post("/api/assets/1/meter-reading", json={"reading": 1}).status_code == 401
        assert client.get("/api/service-types").status_code == 401


class TestCreate:
    def test_creates_car_with_details_and_default_schedules(
        self, cars: TestClient, db: Session
    ) -> None:
        response = cars.post("/api/assets", json={**PILOT, "current_meter_reading": 92_000})
        assert response.status_code == 201, response.text
        body = response.json()

        assert body["type"] == "car"
        assert body["current_meter_reading"] == 92_000
        assert body["meter_unit"] == "miles"
        assert body["active"] is True
        assert body["car_details"]["make"] == "Honda"

        schedules = db.scalars(
            select(MaintenanceSchedule).where(MaintenanceSchedule.asset_id == body["id"])
        ).all()
        assert len(schedules) == len(CAR_SCHEDULE_TEMPLATES)

    def test_meter_unit_is_set_even_without_a_reading(self, cars: TestClient) -> None:
        body = cars.post("/api/assets", json=PILOT).json()
        assert body["current_meter_reading"] is None
        assert body["meter_unit"] == "miles"

    def test_explicit_schedule_list_replaces_the_defaults(
        self, cars: TestClient, db: Session
    ) -> None:
        payload = {
            **PILOT,
            "schedules": [
                {
                    "service_type_id": service_type_id(db, "engine_oil_and_filter"),
                    "interval_meter": 5_000,
                    "interval_days": 180,
                    "due_rule": "whichever_first",
                }
            ],
        }
        body = cars.post("/api/assets", json=payload).json()
        schedules = db.scalars(
            select(MaintenanceSchedule).where(MaintenanceSchedule.asset_id == body["id"])
        ).all()
        assert len(schedules) == 1
        assert schedules[0].interval_meter == 5_000

    def test_empty_schedule_list_creates_none(self, cars: TestClient, db: Session) -> None:
        body = cars.post("/api/assets", json={**PILOT, "schedules": []}).json()
        schedules = db.scalars(
            select(MaintenanceSchedule).where(MaintenanceSchedule.asset_id == body["id"])
        ).all()
        assert schedules == []

    def test_car_requires_details(self, cars: TestClient) -> None:
        response = cars.post("/api/assets", json={"name": "Detail-free"})
        assert response.status_code == 422
        assert "car_details is required" in response.text

    def test_vin_is_normalized_and_unique(self, cars: TestClient) -> None:
        first = cars.post(
            "/api/assets",
            json={**PILOT, "car_details": {**PILOT["car_details"], "vin": " 1hgcm82633a004352 "}},
        )
        assert first.status_code == 201
        assert first.json()["car_details"]["vin"] == "1HGCM82633A004352"

        duplicate = cars.post(
            "/api/assets",
            json={
                "name": "Another",
                "car_details": {
                    "year": 2020,
                    "make": "Honda",
                    "model": "CR-V",
                    "vin": "1HGCM82633A004352",
                },
            },
        )
        assert duplicate.status_code == 409

    def test_two_cars_without_vins_are_both_allowed(self, cars: TestClient) -> None:
        assert cars.post("/api/assets", json=PILOT).status_code == 201
        assert (
            cars.post(
                "/api/assets",
                json={
                    "name": "CR-V",
                    "car_details": {"year": 2026, "make": "Honda", "model": "CR-V Hybrid"},
                },
            ).status_code
            == 201
        )

    def test_unknown_service_type_rejected(self, cars: TestClient) -> None:
        response = cars.post(
            "/api/assets",
            json={
                **PILOT,
                "schedules": [
                    {"service_type_id": 9999, "interval_meter": 1000, "due_rule": "meter_only"}
                ],
            },
        )
        assert response.status_code == 400
        assert "9999" in response.text

    def test_duplicate_service_type_in_schedules_rejected(
        self, cars: TestClient, db: Session
    ) -> None:
        oil = service_type_id(db, "engine_oil_and_filter")
        response = cars.post(
            "/api/assets",
            json={
                **PILOT,
                "schedules": [
                    {"service_type_id": oil, "interval_meter": 5_000, "due_rule": "meter_only"},
                    {"service_type_id": oil, "interval_meter": 7_500, "due_rule": "meter_only"},
                ],
            },
        )
        assert response.status_code == 422
        assert "at most once" in response.text

    def test_negative_meter_reading_rejected(self, cars: TestClient) -> None:
        response = cars.post("/api/assets", json={**PILOT, "current_meter_reading": -5})
        assert response.status_code == 422

    def test_implausible_year_rejected(self, cars: TestClient) -> None:
        response = cars.post(
            "/api/assets",
            json={"name": "Time machine", "car_details": {"year": 1815, "make": "X", "model": "Y"}},
        )
        assert response.status_code == 422


class TestScheduleIntervalValidation:
    @pytest.mark.parametrize(
        ("due_rule", "interval_meter", "interval_days", "expected"),
        [
            ("meter_only", None, None, "requires interval_meter"),
            ("time_only", None, None, "requires interval_days"),
            ("whichever_first", 7_500, None, "requires interval_days"),
            ("meter_only", 7_500, 365, "ignores interval_days"),
            ("time_only", 7_500, 365, "ignores interval_meter"),
        ],
    )
    def test_intervals_must_match_the_due_rule(
        self,
        cars: TestClient,
        db: Session,
        due_rule: str,
        interval_meter: int | None,
        interval_days: int | None,
        expected: str,
    ) -> None:
        response = cars.post(
            "/api/assets",
            json={
                **PILOT,
                "schedules": [
                    {
                        "service_type_id": service_type_id(db, "engine_oil_and_filter"),
                        "interval_meter": interval_meter,
                        "interval_days": interval_days,
                        "due_rule": due_rule,
                    }
                ],
            },
        )
        assert response.status_code == 422
        assert expected in response.text


class TestListAndGet:
    def test_list_excludes_archived_by_default(self, cars: TestClient) -> None:
        keep = cars.post("/api/assets", json=PILOT).json()
        gone = cars.post(
            "/api/assets",
            json={
                "name": "Sold",
                "car_details": {"year": 2010, "make": "Toyota", "model": "Prius"},
            },
        ).json()
        cars.delete(f"/api/assets/{gone['id']}")

        names = [a["name"] for a in cars.get("/api/assets").json()]
        assert names == [keep["name"]]

        all_names = {a["name"] for a in cars.get("/api/assets?include_archived=true").json()}
        assert all_names == {keep["name"], "Sold"}

    def test_get_unknown_asset_is_404(self, cars: TestClient) -> None:
        assert cars.get("/api/assets/4242").status_code == 404


class TestUpdate:
    def test_patch_updates_only_supplied_fields(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json={**PILOT, "notes": "keep me"}).json()
        updated = cars.patch(f"/api/assets/{created['id']}", json={"name": "Renamed"}).json()
        assert updated["name"] == "Renamed"
        assert updated["notes"] == "keep me"
        assert updated["car_details"]["model"] == "Pilot"

    def test_patch_nested_car_details(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json=PILOT).json()
        updated = cars.patch(
            f"/api/assets/{created['id']}", json={"car_details": {"license_plate": "ABC-1234"}}
        ).json()
        assert updated["car_details"]["license_plate"] == "ABC-1234"
        assert updated["car_details"]["make"] == "Honda"

    def test_patch_cannot_change_the_meter(self, cars: TestClient) -> None:
        """The meter has a dedicated endpoint that guards against going backwards."""
        created = cars.post("/api/assets", json={**PILOT, "current_meter_reading": 90_000}).json()
        updated = cars.patch(
            f"/api/assets/{created['id']}", json={"current_meter_reading": 5}
        ).json()
        assert updated["current_meter_reading"] == 90_000

    def test_archive_then_restore(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json=PILOT).json()
        assert cars.delete(f"/api/assets/{created['id']}").status_code == 204
        assert cars.get(f"/api/assets/{created['id']}").json()["active"] is False

        restored = cars.patch(f"/api/assets/{created['id']}", json={"active": True}).json()
        assert restored["active"] is True

    def test_archiving_preserves_schedules(self, cars: TestClient, db: Session) -> None:
        created = cars.post("/api/assets", json=PILOT).json()
        cars.delete(f"/api/assets/{created['id']}")
        remaining = db.scalars(
            select(MaintenanceSchedule).where(MaintenanceSchedule.asset_id == created["id"])
        ).all()
        assert len(remaining) == len(CAR_SCHEDULE_TEMPLATES)


class TestMeterReading:
    def test_raising_the_meter(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json={**PILOT, "current_meter_reading": 90_000}).json()
        response = cars.post(f"/api/assets/{created['id']}/meter-reading", json={"reading": 91_500})
        assert response.status_code == 200
        assert response.json()["current_meter_reading"] == 91_500

    def test_lowering_is_rejected_by_default(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json={**PILOT, "current_meter_reading": 90_000}).json()
        response = cars.post(f"/api/assets/{created['id']}/meter-reading", json={"reading": 9_000})
        assert response.status_code == 409
        assert "allow_decrease" in response.text

    def test_lowering_allowed_when_correcting_a_typo(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json={**PILOT, "current_meter_reading": 900_000}).json()
        response = cars.post(
            f"/api/assets/{created['id']}/meter-reading",
            json={"reading": 90_000, "allow_decrease": True},
        )
        assert response.status_code == 200
        assert response.json()["current_meter_reading"] == 90_000

    def test_first_reading_on_a_meterless_asset(self, cars: TestClient) -> None:
        created = cars.post("/api/assets", json=PILOT).json()
        response = cars.post(f"/api/assets/{created['id']}/meter-reading", json={"reading": 10})
        assert response.status_code == 200
        assert response.json()["current_meter_reading"] == 10


class TestReferenceData:
    def test_service_types_are_sorted_and_exclude_inactive(
        self, cars: TestClient, db: Session
    ) -> None:
        body = cars.get("/api/service-types").json()
        assert [st["sort_order"] for st in body] == sorted(st["sort_order"] for st in body)

        other = db.scalar(select(ServiceType).where(ServiceType.key == "other"))
        assert other is not None
        other.active = False
        db.commit()

        keys = {st["key"] for st in cars.get("/api/service-types").json()}
        assert "other" not in keys
        assert "other" in {
            st["key"] for st in cars.get("/api/service-types?include_inactive=true").json()
        }

    def test_schedule_templates_resolve_service_type_ids(self, cars: TestClient) -> None:
        body = cars.get("/api/schedule-templates?asset_type=car").json()
        assert len(body) == len(CAR_SCHEDULE_TEMPLATES)
        assert all(t["service_type_id"] > 0 for t in body)
        assert {t["service_type_key"] for t in body} == {
            t.service_type_key for t in CAR_SCHEDULE_TEMPLATES
        }

    def test_templates_are_skipped_when_vocabulary_is_missing(
        self, auth_client: TestClient, db: Session
    ) -> None:
        """Unseeded database: creating a car should still work, just with no schedules."""
        assert db.scalar(select(Asset)) is None
        assert auth_client.get("/api/schedule-templates").json() == []
        assert auth_client.post("/api/assets", json=PILOT).status_code == 201
