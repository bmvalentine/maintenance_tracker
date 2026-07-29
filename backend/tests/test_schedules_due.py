"""The §5.1 due-date matrix, tested against the service layer directly."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.models import (
    Asset,
    AssetType,
    CarDetails,
    DueRule,
    MaintenanceSchedule,
    MeterUnit,
    ScheduleStatus,
    ServiceType,
)
from app.services.schedules import compute_due, worst_status

TODAY = date(2026, 7, 1)


@pytest.fixture
def asset(db: Session) -> Asset:
    car = Asset(
        type=AssetType.car,
        name="Pilot",
        current_meter_reading=90_000,
        meter_unit=MeterUnit.miles,
        car_details=CarDetails(year=2015, make="Honda", model="Pilot"),
    )
    db.add(car)
    db.commit()
    return car


@pytest.fixture
def oil(db: Session) -> ServiceType:
    st = ServiceType(key="engine_oil_and_filter", label="Oil", is_builtin=True)
    db.add(st)
    db.commit()
    return st


def schedule(
    db: Session,
    asset: Asset,
    oil: ServiceType,
    **kwargs: object,
) -> MaintenanceSchedule:
    defaults: dict[str, object] = {
        "asset_id": asset.id,
        "service_type_id": oil.id,
        "due_rule": DueRule.meter_only,
        "interval_meter": 7_500,
    }
    defaults.update(kwargs)
    sched = MaintenanceSchedule(**defaults)  # type: ignore[arg-type]
    db.add(sched)
    db.commit()
    return sched


class TestMeterOnly:
    @pytest.mark.parametrize(
        ("last_meter", "expected", "expected_remaining"),
        [
            (85_000, ScheduleStatus.ok, 2_500),  # due at 92,500, 2,500 to go
            (83_000, ScheduleStatus.due_soon, 500),  # due at 90,500, exactly at threshold
            (82_600, ScheduleStatus.due_soon, 100),
            (82_500, ScheduleStatus.overdue, 0),  # due exactly now
            (80_000, ScheduleStatus.overdue, -2_500),
        ],
    )
    def test_thresholds(
        self,
        db: Session,
        asset: Asset,
        oil: ServiceType,
        last_meter: int,
        expected: ScheduleStatus,
        expected_remaining: int,
    ) -> None:
        sched = schedule(db, asset, oil, last_performed_meter_reading=last_meter)
        result = compute_due(sched, current_meter_reading=90_000, today=TODAY)

        assert result.status is expected
        assert result.next_due_meter_reading == last_meter + 7_500
        assert result.meter_remaining == expected_remaining
        assert result.next_due_date is None

    def test_time_is_ignored_even_if_a_date_baseline_exists(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        sched = schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=85_000,
            last_performed_date=date(2000, 1, 1),
        )
        result = compute_due(sched, current_meter_reading=90_000, today=TODAY)
        assert result.status is ScheduleStatus.ok
        assert result.next_due_date is None


class TestTimeOnly:
    @pytest.mark.parametrize(
        ("last_date", "expected", "expected_days"),
        [
            (date(2026, 6, 1), ScheduleStatus.ok, 335),
            (date(2025, 7, 1), ScheduleStatus.overdue, 0),  # due exactly today
            (date(2025, 7, 15), ScheduleStatus.due_soon, 14),
            (date(2025, 6, 1), ScheduleStatus.overdue, -30),
            (date(2025, 7, 31), ScheduleStatus.due_soon, 30),  # exactly at threshold
            (date(2025, 8, 1), ScheduleStatus.ok, 31),  # one day past it
        ],
    )
    def test_thresholds(
        self,
        db: Session,
        asset: Asset,
        oil: ServiceType,
        last_date: date,
        expected: ScheduleStatus,
        expected_days: int,
    ) -> None:
        sched = schedule(
            db,
            asset,
            oil,
            due_rule=DueRule.time_only,
            interval_meter=None,
            interval_days=365,
            last_performed_date=last_date,
        )
        result = compute_due(sched, current_meter_reading=90_000, today=TODAY)

        assert result.status is expected
        assert result.days_remaining == expected_days
        assert result.next_due_meter_reading is None


class TestWhicheverFirst:
    def _schedule(self, db: Session, asset: Asset, oil: ServiceType, **kw: object):
        return schedule(
            db,
            asset,
            oil,
            due_rule=DueRule.whichever_first,
            interval_meter=7_500,
            interval_days=365,
            **kw,
        )

    def test_ok_when_both_halves_are_ok(self, db: Session, asset: Asset, oil: ServiceType) -> None:
        sched = self._schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=85_000,
            last_performed_date=date(2026, 6, 1),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.ok
        )

    def test_meter_overdue_wins_over_a_healthy_date(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        sched = self._schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=80_000,
            last_performed_date=date(2026, 6, 1),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.overdue
        )

    def test_date_overdue_wins_over_a_healthy_meter(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        sched = self._schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=89_000,
            last_performed_date=date(2024, 1, 1),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.overdue
        )

    def test_overdue_outranks_due_soon(self, db: Session, asset: Asset, oil: ServiceType) -> None:
        sched = self._schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=82_000,
            last_performed_date=date(2025, 7, 15),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.overdue
        )


class TestUnknownStatus:
    def test_no_baseline_at_all_is_unknown(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        """A freshly seeded template has nothing to compute a due point from."""
        sched = schedule(db, asset, oil)
        result = compute_due(sched, current_meter_reading=90_000, today=TODAY)
        assert result.status is ScheduleStatus.unknown
        assert result.next_due_meter_reading is None

    def test_asset_with_no_meter_reading_is_unknown(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        sched = schedule(db, asset, oil, last_performed_meter_reading=85_000)
        result = compute_due(sched, current_meter_reading=None, today=TODAY)
        assert result.status is ScheduleStatus.unknown
        # The due point is still worth showing even when it can't be compared.
        assert result.next_due_meter_reading == 92_500

    def test_half_known_and_healthy_is_unknown_not_ok(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        """Claiming 'ok' from a half-checked rule would be false reassurance."""
        sched = schedule(
            db,
            asset,
            oil,
            due_rule=DueRule.whichever_first,
            interval_meter=7_500,
            interval_days=365,
            last_performed_date=date(2026, 6, 1),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.unknown
        )

    def test_half_known_and_overdue_still_reports_overdue(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        """More information could only confirm it, so report the definite answer."""
        sched = schedule(
            db,
            asset,
            oil,
            due_rule=DueRule.whichever_first,
            interval_meter=7_500,
            interval_days=365,
            last_performed_date=date(2020, 1, 1),
        )
        assert compute_due(sched, current_meter_reading=90_000, today=TODAY).status is (
            ScheduleStatus.overdue
        )


class TestLastPerformedResolution:
    def test_linked_record_supersedes_the_override_fields(
        self, db: Session, asset: Asset, oil: ServiceType
    ) -> None:
        from decimal import Decimal

        from app.models import CoverageType, MaintenanceRecord, User

        user = User(username="u", password_hash="x", display_name="U")
        db.add(user)
        db.commit()

        record = MaintenanceRecord(
            asset_id=asset.id,
            service_date=date(2026, 5, 1),
            meter_reading=88_000,
            service_type_id=oil.id,
            coverage_type=CoverageType.out_of_pocket,
            total_cost=Decimal("0.00"),
            created_by_id=user.id,
        )
        db.add(record)
        db.commit()

        sched = schedule(
            db,
            asset,
            oil,
            last_performed_meter_reading=10_000,  # stale override
            last_performed_record_id=record.id,
        )
        db.refresh(sched)

        result = compute_due(sched, current_meter_reading=90_000, today=TODAY)
        assert result.last_performed_meter_reading == 88_000
        assert result.next_due_meter_reading == 95_500


class TestWorstStatus:
    @pytest.mark.parametrize(
        ("statuses", "expected"),
        [
            # Nothing tracked means nothing is wrong.
            ([], ScheduleStatus.ok),
            ([ScheduleStatus.ok], ScheduleStatus.ok),
            ([ScheduleStatus.unknown], ScheduleStatus.unknown),
            # One unassessable schedule must not be absorbed into a clean result.
            ([ScheduleStatus.ok, ScheduleStatus.unknown], ScheduleStatus.unknown),
            ([ScheduleStatus.due_soon, ScheduleStatus.ok], ScheduleStatus.due_soon),
            ([ScheduleStatus.due_soon, ScheduleStatus.unknown], ScheduleStatus.due_soon),
            ([ScheduleStatus.due_soon, ScheduleStatus.overdue], ScheduleStatus.overdue),
            ([ScheduleStatus.overdue, ScheduleStatus.unknown], ScheduleStatus.overdue),
        ],
    )
    def test_severity_ordering(
        self, statuses: list[ScheduleStatus], expected: ScheduleStatus
    ) -> None:
        assert worst_status(statuses) is expected
