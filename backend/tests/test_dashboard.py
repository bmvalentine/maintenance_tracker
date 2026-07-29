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


def make_car(client: TestClient, name: str, meter: int | None = 90_000) -> dict:
    return client.post(
        "/api/assets",
        json={
            "name": name,
            "current_meter_reading": meter,
            "schedules": [],
            "car_details": {"year": 2015, "make": "Honda", "model": "Pilot"},
        },
    ).json()


def add_schedule(client: TestClient, asset_id: int, **kwargs: object) -> dict:
    payload: dict[str, object] = {"due_rule": "meter_only", "interval_meter": 7_500}
    payload.update(kwargs)
    response = client.post(f"/api/assets/{asset_id}/schedules", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def cars(auth_client: TestClient, service_types: None) -> TestClient:
    return auth_client


class TestDashboard:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/dashboard").status_code == 401

    def test_empty_when_no_assets(self, cars: TestClient) -> None:
        body = cars.get("/api/dashboard").json()
        assert body["assets"] == []
        assert body["totals"] == {"ok": 0, "due_soon": 0, "overdue": 0, "unknown": 0}
        assert body["generated_on"]

    def test_counts_and_overall_status_per_car(self, cars: TestClient, db: Session) -> None:
        car = make_car(cars, "Pilot")
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=88_000,  # due at 95,500 -> ok
        )
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "tire_rotation"),
            last_performed_meter_reading=80_000,  # due at 87,500 -> overdue
        )
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "brake_service"),
            # no baseline -> unknown
        )

        card = cars.get("/api/dashboard").json()["assets"][0]
        assert card["counts"] == {"ok": 1, "due_soon": 0, "overdue": 1, "unknown": 1}
        assert card["status"] == "overdue"

    def test_attention_list_excludes_ok_and_sorts_worst_first(
        self, cars: TestClient, db: Session
    ) -> None:
        car = make_car(cars, "Pilot")
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=88_000,  # ok
        )
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "tire_rotation"),
            last_performed_meter_reading=80_000,  # overdue
        )
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "coolant"),
            last_performed_meter_reading=82_800,  # due at 90,300 -> due_soon
        )
        add_schedule(cars, car["id"], service_type_id=st_id(db, "brake_service"))  # unknown

        attention = cars.get("/api/dashboard").json()["assets"][0]["attention"]
        assert [a["status"] for a in attention] == ["overdue", "due_soon", "unknown"]
        assert "engine_oil_and_filter" not in {a["service_type"]["key"] for a in attention}

    def test_cars_needing_attention_come_first(self, cars: TestClient, db: Session) -> None:
        # Named so that alphabetical order alone would put the healthy car first.
        healthy = make_car(cars, "A Healthy Car")
        troubled = make_car(cars, "Z Troubled Car")
        add_schedule(
            cars,
            healthy["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=88_000,
        )
        add_schedule(
            cars,
            troubled["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=70_000,
        )

        names = [c["asset"]["name"] for c in cars.get("/api/dashboard").json()["assets"]]
        assert names == ["Z Troubled Car", "A Healthy Car"]

    def test_totals_sum_across_cars(self, cars: TestClient, db: Session) -> None:
        for name in ("Pilot", "CR-V"):
            car = make_car(cars, name)
            add_schedule(
                cars,
                car["id"],
                service_type_id=st_id(db, "engine_oil_and_filter"),
                last_performed_meter_reading=70_000,  # overdue
            )
            add_schedule(cars, car["id"], service_type_id=st_id(db, "tire_rotation"))  # unknown

        body = cars.get("/api/dashboard").json()
        assert body["totals"] == {"ok": 0, "due_soon": 0, "overdue": 2, "unknown": 2}

    def test_archived_cars_are_excluded(self, cars: TestClient, db: Session) -> None:
        gone = make_car(cars, "Sold")
        add_schedule(
            cars,
            gone["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=70_000,
        )
        cars.delete(f"/api/assets/{gone['id']}")

        body = cars.get("/api/dashboard").json()
        assert body["assets"] == []
        assert body["totals"]["overdue"] == 0

    def test_deactivated_schedules_are_excluded(self, cars: TestClient, db: Session) -> None:
        car = make_car(cars, "Pilot")
        sched = add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=70_000,
        )
        cars.delete(f"/api/schedules/{sched['id']}")

        card = cars.get("/api/dashboard").json()["assets"][0]
        assert card["counts"] == {"ok": 0, "due_soon": 0, "overdue": 0, "unknown": 0}
        assert card["status"] == "ok"

    def test_car_with_no_schedules_is_ok_not_unknown(self, cars: TestClient) -> None:
        """Nothing tracked means nothing is wrong, unlike a schedule lacking a baseline."""
        make_car(cars, "Pilot")
        card = cars.get("/api/dashboard").json()["assets"][0]
        assert card["status"] == "ok"
        assert card["attention"] == []

    def test_one_unknown_schedule_stops_a_car_reading_as_ok(
        self, cars: TestClient, db: Session
    ) -> None:
        """Otherwise a mostly-unbaselined new car would show a clean bill of health."""
        car = make_car(cars, "CR-V")
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=88_000,  # ok
        )
        add_schedule(cars, car["id"], service_type_id=st_id(db, "tire_rotation"))  # unknown

        card = cars.get("/api/dashboard").json()["assets"][0]
        assert card["counts"] == {"ok": 1, "due_soon": 0, "overdue": 0, "unknown": 1}
        assert card["status"] == "unknown"

    def test_a_real_problem_outranks_an_unknown(self, cars: TestClient, db: Session) -> None:
        car = make_car(cars, "Pilot")
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=70_000,  # overdue
        )
        add_schedule(cars, car["id"], service_type_id=st_id(db, "tire_rotation"))  # unknown

        assert cars.get("/api/dashboard").json()["assets"][0]["status"] == "overdue"

    def test_car_without_a_meter_reading_reports_unknown(
        self, cars: TestClient, db: Session
    ) -> None:
        car = make_car(cars, "Pilot", meter=None)
        add_schedule(
            cars,
            car["id"],
            service_type_id=st_id(db, "engine_oil_and_filter"),
            last_performed_meter_reading=88_000,
        )
        card = cars.get("/api/dashboard").json()["assets"][0]
        assert card["status"] == "unknown"

    def test_matches_the_per_asset_schedule_endpoint(self, cars: TestClient, db: Session) -> None:
        """The dashboard must not compute status differently from the detail view."""
        car = make_car(cars, "Pilot")
        for key, baseline in (
            ("engine_oil_and_filter", 88_000),
            ("tire_rotation", 80_000),
            ("coolant", 82_800),
        ):
            add_schedule(
                cars,
                car["id"],
                service_type_id=st_id(db, key),
                last_performed_meter_reading=baseline,
            )

        detail = {
            s["id"]: s["status"] for s in cars.get(f"/api/assets/{car['id']}/schedules").json()
        }
        card = cars.get("/api/dashboard").json()["assets"][0]
        for schedule in card["attention"]:
            assert detail[schedule["id"]] == schedule["status"]

    def test_query_count_does_not_grow_with_car_count(self, cars: TestClient, db: Session) -> None:
        """Guards against someone reintroducing a per-car query inside the loop.

        Three cars are used because a per-car query would push the count past the
        ceiling while a fixed number of bulk queries would not.
        """
        from sqlalchemy import event

        from app.db import engine

        for name in ("Pilot", "CR-V", "Truck"):
            car = make_car(cars, name)
            add_schedule(
                cars,
                car["id"],
                service_type_id=st_id(db, "engine_oil_and_filter"),
                last_performed_meter_reading=70_000,
            )

        statements: list[str] = []

        def record(conn, cursor, statement, params, context, executemany):  # noqa: ANN001
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)

        event.listen(engine, "before_cursor_execute", record)
        try:
            cars.get("/api/dashboard")
        finally:
            event.remove(engine, "before_cursor_execute", record)

        # One for the user session, one for assets, one for schedules.
        assert len(statements) <= 4, "\n\n".join(statements)
