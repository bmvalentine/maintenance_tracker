"""Schedule CRUD, auto-linking (§4.5), and mark-complete, through the API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ServiceType

PILOT = {
    "name": "Barry's Pilot",
    "current_meter_reading": 90_000,
    "car_details": {"year": 2015, "make": "Honda", "model": "Pilot"},
}


def st_id(db: Session, key: str) -> int:
    service_type = db.scalar(select(ServiceType).where(ServiceType.key == key))
    assert service_type is not None
    return service_type.id


@pytest.fixture
def car(auth_client: TestClient, service_types: None) -> dict:
    return auth_client.post("/api/assets", json={**PILOT, "schedules": []}).json()


def add_schedule(client: TestClient, asset_id: int, **kwargs: object) -> dict:
    payload: dict[str, object] = {"due_rule": "meter_only", "interval_meter": 7_500}
    payload.update(kwargs)
    response = client.post(f"/api/assets/{asset_id}/schedules", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


class TestCrud:
    def test_create_and_read_back(self, auth_client: TestClient, car: dict, db: Session) -> None:
        created = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        assert created["service_type"]["key"] == "engine_oil_and_filter"
        assert created["status"] == "unknown"
        assert created["next_due_meter_reading"] is None

    def test_duplicate_active_service_type_rejected(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        add_schedule(auth_client, car["id"], service_type_id=oil)
        response = auth_client.post(
            f"/api/assets/{car['id']}/schedules",
            json={"service_type_id": oil, "due_rule": "meter_only", "interval_meter": 7_500},
        )
        assert response.status_code == 409

    def test_deactivate_then_recreate_same_type(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        first = add_schedule(auth_client, car["id"], service_type_id=oil)
        assert auth_client.delete(f"/api/schedules/{first['id']}").status_code == 204
        add_schedule(auth_client, car["id"], service_type_id=oil, interval_meter=5_000)

    def test_reactivating_into_a_conflict_is_rejected(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        first = add_schedule(auth_client, car["id"], service_type_id=oil)
        auth_client.delete(f"/api/schedules/{first['id']}")
        add_schedule(auth_client, car["id"], service_type_id=oil, interval_meter=5_000)

        response = auth_client.patch(f"/api/schedules/{first['id']}", json={"active": True})
        assert response.status_code == 409

    def test_patch_validates_against_the_merged_result(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        """Switching rule without supplying the interval it needs must fail."""
        created = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        response = auth_client.patch(
            f"/api/schedules/{created['id']}", json={"due_rule": "time_only"}
        )
        assert response.status_code == 422
        assert "requires interval_days" in response.text

    def test_patch_can_switch_rule_when_given_both_parts(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        created = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        updated = auth_client.patch(
            f"/api/schedules/{created['id']}",
            json={"due_rule": "time_only", "interval_meter": None, "interval_days": 365},
        )
        assert updated.status_code == 200
        assert updated.json()["due_rule"] == "time_only"

    def test_list_excludes_inactive_by_default(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        created = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        auth_client.delete(f"/api/schedules/{created['id']}")
        assert auth_client.get(f"/api/assets/{car['id']}/schedules").json() == []
        assert (
            len(auth_client.get(f"/api/assets/{car['id']}/schedules?include_inactive=true").json())
            == 1
        )

    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/assets/1/schedules").status_code == 401
        assert client.patch("/api/schedules/1", json={}).status_code == 401
        assert client.post("/api/schedules/1/complete", json={}).status_code == 401


class TestAutoLinking:
    def test_logging_a_record_updates_last_performed(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        sched = add_schedule(auth_client, car["id"], service_type_id=oil)

        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        )

        refreshed = auth_client.get(f"/api/schedules/{sched['id']}").json()
        assert refreshed["last_performed_meter_reading"] == 89_000
        assert refreshed["next_due_meter_reading"] == 96_500
        assert refreshed["status"] == "ok"

    def test_only_the_matching_service_type_is_linked(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil_sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": st_id(db, "brake_service"),
                "total_cost": "300.00",
            },
        )
        assert (
            auth_client.get(f"/api/schedules/{oil_sched['id']}").json()["last_performed_record_id"]
            is None
        )

    def test_newest_record_wins_regardless_of_entry_order(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        sched = add_schedule(auth_client, car["id"], service_type_id=oil)

        for service_date, meter in (("2026-06-01", 89_000), ("2025-01-01", 70_000)):
            auth_client.post(
                f"/api/assets/{car['id']}/records",
                json={
                    "service_date": service_date,
                    "meter_reading": meter,
                    "service_type_id": oil,
                    "total_cost": "50.00",
                },
            )

        assert (
            auth_client.get(f"/api/schedules/{sched['id']}").json()["last_performed_meter_reading"]
            == 89_000
        )

    def test_deleting_the_linked_record_falls_back_to_the_previous_one(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        sched = add_schedule(auth_client, car["id"], service_type_id=oil)

        older = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2025-01-01",
                "meter_reading": 70_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        ).json()
        newer = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        ).json()

        auth_client.delete(f"/api/records/{newer['id']}")

        refreshed = auth_client.get(f"/api/schedules/{sched['id']}").json()
        assert refreshed["last_performed_record_id"] == older["id"]
        assert refreshed["last_performed_meter_reading"] == 70_000

    def test_deleting_the_only_record_clears_the_link(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        sched = add_schedule(auth_client, car["id"], service_type_id=oil)
        record = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        ).json()

        auth_client.delete(f"/api/records/{record['id']}")

        refreshed = auth_client.get(f"/api/schedules/{sched['id']}").json()
        assert refreshed["last_performed_record_id"] is None
        assert refreshed["status"] == "unknown"

    def test_changing_a_record_service_type_relinks_both_schedules(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        brakes = st_id(db, "brake_service")
        oil_sched = add_schedule(auth_client, car["id"], service_type_id=oil)
        brake_sched = add_schedule(auth_client, car["id"], service_type_id=brakes)

        record = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        ).json()
        assert (
            auth_client.get(f"/api/schedules/{oil_sched['id']}").json()["last_performed_record_id"]
            == record["id"]
        )

        auth_client.patch(f"/api/records/{record['id']}", json={"service_type_id": brakes})

        assert (
            auth_client.get(f"/api/schedules/{oil_sched['id']}").json()["last_performed_record_id"]
            is None
        )
        assert (
            auth_client.get(f"/api/schedules/{brake_sched['id']}").json()[
                "last_performed_record_id"
            ]
            == record["id"]
        )

    def test_a_new_schedule_picks_up_existing_history(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        )
        created = add_schedule(auth_client, car["id"], service_type_id=oil)
        assert created["last_performed_meter_reading"] == 89_000


class TestManualLink:
    def test_manual_link_to_a_mismatched_record(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        """§4.5's escape hatch for mismatched service-type naming."""
        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        other = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": st_id(db, "other"),
                "total_cost": "50.00",
            },
        ).json()

        linked = auth_client.patch(
            f"/api/schedules/{sched['id']}", json={"last_performed_record_id": other["id"]}
        ).json()
        assert linked["last_performed_meter_reading"] == 89_000

    def test_manual_link_survives_an_unrelated_record(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        other = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": st_id(db, "other"),
                "total_cost": "50.00",
            },
        ).json()
        auth_client.patch(
            f"/api/schedules/{sched['id']}", json={"last_performed_record_id": other["id"]}
        )

        auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-15",
                "meter_reading": 89_500,
                "service_type_id": st_id(db, "brake_service"),
                "total_cost": "10.00",
            },
        )

        assert (
            auth_client.get(f"/api/schedules/{sched['id']}").json()["last_performed_record_id"]
            == other["id"]
        )

    def test_clearing_a_manual_link_hands_control_back_to_auto_linking(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        sched = add_schedule(auth_client, car["id"], service_type_id=oil)

        matching = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 89_000,
                "service_type_id": oil,
                "total_cost": "50.00",
            },
        ).json()
        mismatched = auth_client.post(
            f"/api/assets/{car['id']}/records",
            json={
                "service_date": "2026-06-20",
                "meter_reading": 89_800,
                "service_type_id": st_id(db, "other"),
                "total_cost": "50.00",
            },
        ).json()

        pinned = auth_client.patch(
            f"/api/schedules/{sched['id']}",
            json={"last_performed_record_id": mismatched["id"]},
        ).json()
        assert pinned["manual_link"] is True
        assert pinned["last_performed_record_id"] == mismatched["id"]

        released = auth_client.patch(
            f"/api/schedules/{sched['id']}", json={"last_performed_record_id": None}
        ).json()
        assert released["manual_link"] is False
        assert released["last_performed_record_id"] == matching["id"]

    def test_cannot_link_to_another_assets_record(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        other_car = auth_client.post(
            "/api/assets",
            json={
                "name": "CR-V",
                "schedules": [],
                "car_details": {"year": 2026, "make": "Honda", "model": "CR-V"},
            },
        ).json()
        foreign = auth_client.post(
            f"/api/assets/{other_car['id']}/records",
            json={
                "service_date": "2026-06-01",
                "meter_reading": 100,
                "service_type_id": st_id(db, "engine_oil_and_filter"),
                "total_cost": "50.00",
            },
        ).json()

        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        response = auth_client.patch(
            f"/api/schedules/{sched['id']}", json={"last_performed_record_id": foreign["id"]}
        )
        assert response.status_code == 400
        assert "another asset" in response.text


class TestMarkComplete:
    def test_creates_a_linked_record_and_resets_the_schedule(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        sched = add_schedule(
            auth_client,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=80_000,
        )
        assert auth_client.get(f"/api/schedules/{sched['id']}").json()["status"] == "overdue"

        response = auth_client.post(
            f"/api/schedules/{sched['id']}/complete",
            json={
                "service_date": "2026-07-01",
                "meter_reading": 90_500,
                "provider": "DIY",
                "total_cost": "58.00",
            },
        )
        assert response.status_code == 201
        assert response.json()["service_type"]["key"] == "engine_oil_and_filter"

        refreshed = auth_client.get(f"/api/schedules/{sched['id']}").json()
        assert refreshed["last_performed_meter_reading"] == 90_500
        assert refreshed["next_due_meter_reading"] == 98_000
        assert refreshed["status"] == "ok"

    def test_completing_also_rolls_the_asset_meter_forward(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        auth_client.post(
            f"/api/schedules/{sched['id']}/complete",
            json={"service_date": "2026-07-01", "meter_reading": 93_000},
        )
        assert auth_client.get(f"/api/assets/{car['id']}").json()["current_meter_reading"] == 93_000

    def test_meter_reading_still_required_for_cars(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        response = auth_client.post(
            f"/api/schedules/{sched['id']}/complete", json={"service_date": "2026-07-01"}
        )
        assert response.status_code == 400

    def test_cannot_complete_an_inactive_schedule(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        sched = add_schedule(
            auth_client, car["id"], service_type_id=st_id(db, "engine_oil_and_filter")
        )
        auth_client.delete(f"/api/schedules/{sched['id']}")
        response = auth_client.post(
            f"/api/schedules/{sched['id']}/complete",
            json={"service_date": "2026-07-01", "meter_reading": 91_000},
        )
        assert response.status_code == 400


class TestCustomServiceTypes:
    def test_create_and_use_a_custom_type(
        self, auth_client: TestClient, car: dict, db: Session
    ) -> None:
        created = auth_client.post(
            "/api/service-types", json={"key": "Windshield Chip Repair", "label": "Windshield Chip"}
        )
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["key"] == "windshield_chip_repair"
        assert body["is_builtin"] is False

        add_schedule(auth_client, car["id"], service_type_id=body["id"])

    def test_duplicate_key_rejected(self, auth_client: TestClient, service_types: None) -> None:
        response = auth_client.post(
            "/api/service-types", json={"key": "engine_oil_and_filter", "label": "Dupe"}
        )
        assert response.status_code == 409

    def test_key_cannot_be_changed(
        self, auth_client: TestClient, service_types: None, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        auth_client.patch(f"/api/service-types/{oil}", json={"key": "something_else"})
        assert auth_client.get("/api/service-types").json()[0]["key"] == "engine_oil_and_filter"

    def test_label_and_active_can_be_changed(
        self, auth_client: TestClient, service_types: None, db: Session
    ) -> None:
        oil = st_id(db, "engine_oil_and_filter")
        updated = auth_client.patch(
            f"/api/service-types/{oil}", json={"label": "Oil Change", "active": False}
        ).json()
        assert updated["label"] == "Oil Change"
        assert updated["active"] is False
