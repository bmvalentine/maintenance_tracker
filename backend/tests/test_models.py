"""Schema-level guarantees the service layer is allowed to assume."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import (
    Asset,
    AssetType,
    CarDetails,
    CoverageType,
    DueRule,
    MaintenanceRecord,
    MaintenanceSchedule,
    MeterUnit,
    ServiceType,
    User,
)


def make_car(db: Session, *, name: str = "Test Car", meter: int | None = 50_000) -> Asset:
    asset = Asset(
        type=AssetType.car,
        name=name,
        current_meter_reading=meter,
        meter_unit=MeterUnit.miles if meter is not None else None,
        car_details=CarDetails(year=2015, make="Honda", model="Pilot"),
    )
    db.add(asset)
    db.commit()
    return asset


def make_service_type(db: Session, key: str = "engine_oil_and_filter") -> ServiceType:
    st = ServiceType(key=key, label=key.replace("_", " ").title(), is_builtin=True)
    db.add(st)
    db.commit()
    return st


def make_user(db: Session) -> User:
    user = User(username="tester", password_hash="x", display_name="Tester")
    db.add(user)
    db.commit()
    return user


class TestAssetConstraints:
    def test_meter_reading_requires_a_unit(self, db: Session) -> None:
        db.add(Asset(type=AssetType.car, name="Unitless", current_meter_reading=1_000))
        with pytest.raises(IntegrityError, match="meter_reading_requires_unit"):
            db.commit()

    def test_meter_reading_may_be_absent_entirely(self, db: Session) -> None:
        asset = make_car(db, name="No meter", meter=None)
        assert asset.current_meter_reading is None
        assert asset.meter_unit is None

    def test_negative_meter_reading_rejected(self, db: Session) -> None:
        db.add(
            Asset(
                type=AssetType.car,
                name="Reversed",
                current_meter_reading=-1,
                meter_unit=MeterUnit.miles,
            )
        )
        with pytest.raises(IntegrityError, match="meter_reading_non_negative"):
            db.commit()

    def test_unknown_asset_type_rejected_by_the_orm(self, db: Session) -> None:
        db.add(Asset(type="submarine", name="Nope"))
        with pytest.raises(StatementError):
            db.commit()

    def test_unknown_asset_type_rejected_by_the_database(self, db: Session) -> None:
        """The ORM catches this first, but JSON import (§8) can write rows directly."""
        with pytest.raises(IntegrityError, match="ck_assets_assettype"):
            db.execute(
                text("INSERT INTO assets (type, name, active) VALUES ('submarine', 'Nope', 1)")
            )
            db.commit()

    def test_car_details_cascade_on_asset_delete(self, db: Session) -> None:
        asset = make_car(db)
        db.delete(asset)
        db.commit()
        assert db.scalar(select(func.count()).select_from(CarDetails)) == 0

    def test_vin_unique_but_multiple_nulls_allowed(self, db: Session) -> None:
        make_car(db, name="A")
        make_car(db, name="B")
        assert db.scalar(select(func.count()).select_from(CarDetails)) == 2


class TestMoney:
    def test_decimal_round_trips_exactly(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        user = make_user(db)
        db.add(
            MaintenanceRecord(
                asset_id=asset.id,
                service_date=date(2026, 1, 15),
                meter_reading=50_100,
                service_type_id=st.id,
                coverage_type=CoverageType.out_of_pocket,
                total_cost=Decimal("89.99"),
                created_by_id=user.id,
            )
        )
        db.commit()
        db.expire_all()
        stored = db.scalar(select(MaintenanceRecord))
        assert stored is not None
        assert stored.total_cost == Decimal("89.99")

    def test_repeated_cents_sum_without_float_drift(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        user = make_user(db)
        for _ in range(10):
            db.add(
                MaintenanceRecord(
                    asset_id=asset.id,
                    service_date=date(2026, 1, 15),
                    meter_reading=50_100,
                    service_type_id=st.id,
                    coverage_type=CoverageType.out_of_pocket,
                    total_cost=Decimal("0.10"),
                    created_by_id=user.id,
                )
            )
        db.commit()
        db.expire_all()
        total = sum(
            (r.total_cost for r in db.scalars(select(MaintenanceRecord))), start=Decimal("0.00")
        )
        assert total == Decimal("1.00")

    def test_negative_cost_rejected(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        user = make_user(db)
        db.add(
            MaintenanceRecord(
                asset_id=asset.id,
                service_date=date(2026, 1, 15),
                service_type_id=st.id,
                coverage_type=CoverageType.out_of_pocket,
                total_cost=Decimal("-1.00"),
                created_by_id=user.id,
            )
        )
        with pytest.raises(IntegrityError, match="total_cost_non_negative"):
            db.commit()


class TestForeignKeys:
    def test_foreign_keys_are_actually_enforced(self, db: Session) -> None:
        """SQLite ignores FKs unless PRAGMA foreign_keys=ON is set per connection."""
        user = make_user(db)
        st = make_service_type(db)
        db.add(
            MaintenanceRecord(
                asset_id=9999,
                service_date=date(2026, 1, 15),
                service_type_id=st.id,
                coverage_type=CoverageType.out_of_pocket,
                total_cost=Decimal("10.00"),
                created_by_id=user.id,
            )
        )
        with pytest.raises(IntegrityError, match="FOREIGN KEY"):
            db.commit()


class TestScheduleConstraints:
    def test_meter_only_requires_an_interval(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        db.add(
            MaintenanceSchedule(
                asset_id=asset.id, service_type_id=st.id, due_rule=DueRule.meter_only
            )
        )
        with pytest.raises(IntegrityError, match="interval_matches_due_rule"):
            db.commit()

    def test_whichever_first_requires_both_intervals(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        db.add(
            MaintenanceSchedule(
                asset_id=asset.id,
                service_type_id=st.id,
                due_rule=DueRule.whichever_first,
                interval_meter=7_500,
            )
        )
        with pytest.raises(IntegrityError, match="interval_matches_due_rule"):
            db.commit()

    def test_zero_interval_rejected(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        db.add(
            MaintenanceSchedule(
                asset_id=asset.id,
                service_type_id=st.id,
                due_rule=DueRule.time_only,
                interval_days=0,
            )
        )
        with pytest.raises(IntegrityError, match="interval_days_positive"):
            db.commit()

    def test_only_one_active_schedule_per_asset_and_service_type(self, db: Session) -> None:
        """This uniqueness is what makes §4.5 auto-linking unambiguous."""
        asset = make_car(db)
        st = make_service_type(db)
        for _ in range(2):
            db.add(
                MaintenanceSchedule(
                    asset_id=asset.id,
                    service_type_id=st.id,
                    due_rule=DueRule.meter_only,
                    interval_meter=7_500,
                    active=True,
                )
            )
        # SQLite names the columns rather than the partial index in this message.
        with pytest.raises(IntegrityError, match="UNIQUE constraint failed"):
            db.commit()

    def test_inactive_duplicate_is_allowed(self, db: Session) -> None:
        """Archiving a schedule must not block creating a fresh one for the same type."""
        asset = make_car(db)
        st = make_service_type(db)
        db.add(
            MaintenanceSchedule(
                asset_id=asset.id,
                service_type_id=st.id,
                due_rule=DueRule.meter_only,
                interval_meter=7_500,
                active=False,
            )
        )
        db.add(
            MaintenanceSchedule(
                asset_id=asset.id,
                service_type_id=st.id,
                due_rule=DueRule.meter_only,
                interval_meter=10_000,
                active=True,
            )
        )
        db.commit()
        assert db.scalar(select(func.count()).select_from(MaintenanceSchedule)) == 2

    def test_deleting_linked_record_nulls_the_link(self, db: Session) -> None:
        asset = make_car(db)
        st = make_service_type(db)
        user = make_user(db)
        record = MaintenanceRecord(
            asset_id=asset.id,
            service_date=date(2026, 1, 15),
            meter_reading=50_000,
            service_type_id=st.id,
            coverage_type=CoverageType.out_of_pocket,
            total_cost=Decimal("50.00"),
            created_by_id=user.id,
        )
        db.add(record)
        db.commit()

        schedule = MaintenanceSchedule(
            asset_id=asset.id,
            service_type_id=st.id,
            due_rule=DueRule.meter_only,
            interval_meter=7_500,
            last_performed_record_id=record.id,
        )
        db.add(schedule)
        db.commit()

        db.delete(record)
        db.commit()
        db.expire_all()

        refreshed = db.get(MaintenanceSchedule, schedule.id)
        assert refreshed is not None
        assert refreshed.last_performed_record_id is None
