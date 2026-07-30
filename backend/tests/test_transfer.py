from __future__ import annotations

import csv
import io
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Asset, MaintenanceRecord, ServiceType, User


def st_id(db: Session, key: str) -> int:
    service_type = db.scalar(select(ServiceType).where(ServiceType.key == key))
    assert service_type is not None
    return service_type.id


def make_car(client: TestClient, name: str) -> dict:
    response = client.post(
        "/api/assets",
        json={
            "name": name,
            "current_meter_reading": 128_400,
            "car_details": {
                "year": 2015,
                "make": "Honda",
                "model": name,
                "vin": f"VIN{name.upper()}",
                "license_plate": "BXR-4471",
                "purchase_date": "2015-08-22",
                "purchase_odometer": 12,
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def log(client: TestClient, db: Session, asset_id: int, **overrides: object) -> dict:
    payload: dict[str, object] = {
        "service_date": "2026-01-10",
        "meter_reading": 128_400,
        "service_type_id": st_id(db, "engine_oil_and_filter"),
        "coverage_type": "out_of_pocket",
        "total_cost": "89.99",
        "provider": "Test Shop",
        "notes": "line one\nline two",
    }
    payload.update(overrides)
    response = client.post(f"/api/assets/{asset_id}/records", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def api(auth_client: TestClient, service_types: None) -> TestClient:
    return auth_client


@pytest.fixture
def populated(api: TestClient, db: Session) -> TestClient:
    car = make_car(api, "Pilot")
    log(api, db, car["id"])
    log(api, db, car["id"], service_date="2026-02-01", coverage_type="recall", total_cost="0.00")
    return api


class TestBackupExport:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/export/backup").status_code == 401

    def test_contains_every_table(self, populated: TestClient) -> None:
        body = populated.get("/api/export/backup").json()

        assert body["format"] == "maintenance-tracker-backup"
        assert body["version"] == 1
        for key in (
            "users",
            "service_types",
            "assets",
            "car_details",
            "maintenance_records",
            "maintenance_schedules",
        ):
            assert key in body, key

        assert len(body["assets"]) == 1
        assert len(body["maintenance_records"]) == 2

    def test_includes_password_hashes(self, populated: TestClient) -> None:
        """§8: a restore without hashes would lock both users out."""
        user = populated.get("/api/export/backup").json()["users"][0]
        assert user["password_hash"].startswith("$argon2")

    def test_money_is_an_exact_string(self, populated: TestClient) -> None:
        costs = {
            r["total_cost"]
            for r in populated.get("/api/export/backup").json()["maintenance_records"]
        }
        assert costs == {"89.99", "0.00"}

    def test_timestamps_are_utc_with_a_z(self, populated: TestClient) -> None:
        record = populated.get("/api/export/backup").json()["maintenance_records"][0]
        assert record["created_at"].endswith("Z")

    def test_is_offered_as_a_download(self, populated: TestClient) -> None:
        response = populated.get("/api/export/backup")
        assert "attachment" in response.headers["content-disposition"]
        assert ".json" in response.headers["content-disposition"]


class TestCsvExport:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/export/csv/records").status_code == 401

    def test_headers_are_human_facing(self, populated: TestClient) -> None:
        rows = list(csv.reader(io.StringIO(populated.get("/api/export/csv/records").text)))
        # §8: CSV is human-facing, so "Odometer (mi)" rather than meter_reading.
        assert rows[0] == [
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
        ]

    def test_one_row_per_record(self, populated: TestClient) -> None:
        rows = list(csv.DictReader(io.StringIO(populated.get("/api/export/csv/records").text)))
        assert len(rows) == 2
        assert rows[0]["Car"] == "Pilot"
        assert rows[0]["Cost (USD)"] == "89.99"
        assert rows[0]["Coverage"] == "Out of pocket"
        assert rows[0]["Logged by"] == "Barry"

    def test_embedded_newlines_survive_quoting(self, populated: TestClient) -> None:
        rows = list(csv.DictReader(io.StringIO(populated.get("/api/export/csv/records").text)))
        assert rows[0]["Notes"] == "line one\nline two"

    def test_covered_work_is_still_listed(self, populated: TestClient) -> None:
        rows = list(csv.DictReader(io.StringIO(populated.get("/api/export/csv/records").text)))
        assert {r["Coverage"] for r in rows} == {"Out of pocket", "Recall"}


class TestBackupImport:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.post("/api/import/backup", json={}).status_code == 401

    def test_round_trips(self, populated: TestClient, db: Session) -> None:
        backup = populated.get("/api/export/backup").json()

        # Wipe, then restore and confirm everything came back.
        car_id = populated.get("/api/assets").json()[0]["id"]
        populated.delete(f"/api/assets/{car_id}")

        response = populated.post("/api/import/backup", json=backup)
        assert response.status_code == 200, response.text
        assert response.json()["restored"]["maintenance_records"] == 2

        db.expire_all()
        assert db.scalar(select(Asset).where(Asset.name == "Pilot")) is not None
        assert len(list(db.scalars(select(MaintenanceRecord)))) == 2

    def test_replaces_rather_than_merges(self, populated: TestClient, db: Session) -> None:
        """§8: import is a full restore, not a merge."""
        backup = populated.get("/api/export/backup").json()
        make_car(populated, "Interloper")

        populated.post("/api/import/backup", json=backup)

        db.expire_all()
        names = {a.name for a in db.scalars(select(Asset))}
        assert names == {"Pilot"}

    def test_money_survives_the_round_trip(self, populated: TestClient, db: Session) -> None:
        backup = populated.get("/api/export/backup").json()
        populated.post("/api/import/backup", json=backup)

        db.expire_all()
        costs = {str(r.total_cost) for r in db.scalars(select(MaintenanceRecord))}
        assert costs == {"89.99", "0.00"}

    def test_writes_a_snapshot_before_importing(self, populated: TestClient) -> None:
        """§8 import safety: current data is snapshotted first."""
        backups_dir = get_settings().backups_dir
        before = set(backups_dir.glob("pre-import-*.json")) if backups_dir.exists() else set()

        populated.post("/api/import/backup", json=populated.get("/api/export/backup").json())

        after = set(backups_dir.glob("pre-import-*.json"))
        assert len(after - before) == 1

    def test_snapshot_holds_the_pre_import_data(self, populated: TestClient) -> None:
        import json

        backups_dir = get_settings().backups_dir
        before = set(backups_dir.glob("pre-import-*.json")) if backups_dir.exists() else set()

        # Import a backup whose only car is named differently, then check the
        # snapshot still describes what was there beforehand.
        backup = populated.get("/api/export/backup").json()
        altered = deepcopy(backup)
        altered["assets"][0]["name"] = "Replacement"
        populated.post("/api/import/backup", json=altered)

        snapshot_path = next(iter(set(backups_dir.glob("pre-import-*.json")) - before))
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        assert snapshot["assets"][0]["name"] == "Pilot"

    def test_rejects_a_foreign_file(self, populated: TestClient) -> None:
        response = populated.post("/api/import/backup", json={"format": "something-else"})
        assert response.status_code == 400

    def test_rejects_an_unsupported_version(self, populated: TestClient) -> None:
        backup = populated.get("/api/export/backup").json()
        backup["version"] = 99
        assert populated.post("/api/import/backup", json=backup).status_code == 400

    def test_rejects_a_backup_with_no_users(self, populated: TestClient) -> None:
        backup = populated.get("/api/export/backup").json()
        backup["users"] = []
        response = populated.post("/api/import/backup", json=backup)

        assert response.status_code == 400
        assert "lock you out" in response.json()["detail"]

    def test_rejects_a_missing_section(self, populated: TestClient) -> None:
        backup = populated.get("/api/export/backup").json()
        del backup["assets"]
        assert populated.post("/api/import/backup", json=backup).status_code == 400

    def test_a_failed_import_leaves_data_untouched(
        self, populated: TestClient, db: Session
    ) -> None:
        backup = populated.get("/api/export/backup").json()
        # A record pointing at an asset that the backup never defines.
        backup["maintenance_records"][0]["asset_id"] = 9_999

        response = populated.post("/api/import/backup", json=backup)
        assert response.status_code == 400

        db.expire_all()
        assert db.scalar(select(Asset).where(Asset.name == "Pilot")) is not None
        assert len(list(db.scalars(select(MaintenanceRecord)))) == 2

    def test_signs_the_caller_out(self, populated: TestClient) -> None:
        """Restored accounts are renumbered, so the old session means nothing."""
        backup = populated.get("/api/export/backup").json()
        populated.post("/api/import/backup", json=backup)

        assert populated.get("/api/auth/me").status_code == 401


class TestUsersList:
    def test_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/auth/users").status_code == 401

    def test_lists_accounts_without_hashes(self, api: TestClient, db: Session) -> None:
        body = api.get("/api/auth/users").json()
        assert [u["username"] for u in body] == ["barry"]
        assert "password_hash" not in body[0]
        assert db.scalar(select(User).where(User.username == "barry")) is not None
