from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import DueRule, ServiceType
from app.seed import BUILTIN_SERVICE_TYPES, CAR_SCHEDULE_TEMPLATES, seed_service_types


def test_seeding_is_idempotent(db: Session) -> None:
    first = seed_service_types(db)
    second = seed_service_types(db)
    assert first == len(BUILTIN_SERVICE_TYPES)
    assert second == 0
    assert db.scalar(select(func.count()).select_from(ServiceType)) == len(BUILTIN_SERVICE_TYPES)


def test_seeding_preserves_user_edits_to_builtin_labels(db: Session) -> None:
    seed_service_types(db)
    st = db.scalar(select(ServiceType).where(ServiceType.key == "engine_oil_and_filter"))
    assert st is not None
    st.label = "Oil Change"
    db.commit()

    seed_service_types(db)
    db.expire_all()
    st = db.scalar(select(ServiceType).where(ServiceType.key == "engine_oil_and_filter"))
    assert st is not None
    assert st.label == "Oil Change"


def test_no_recall_service_type(db: Session) -> None:
    """§4.4 design rule: 'recall' is a coverage type, never a service type."""
    keys = {builtin.key for builtin in BUILTIN_SERVICE_TYPES}
    assert "recall" not in keys


class TestCarTemplates:
    def test_every_template_references_a_real_service_type(self) -> None:
        keys = {builtin.key for builtin in BUILTIN_SERVICE_TYPES}
        for template in CAR_SCHEDULE_TEMPLATES:
            assert template.service_type_key in keys

    def test_template_count_and_air_filter_split(self) -> None:
        keys = [t.service_type_key for t in CAR_SCHEDULE_TEMPLATES]
        assert len(CAR_SCHEDULE_TEMPLATES) == 7
        assert "engine_air_filter" in keys
        assert "cabin_air_filter" in keys

    def test_intervals_satisfy_the_due_rule_check_constraint(self) -> None:
        for template in CAR_SCHEDULE_TEMPLATES:
            match template.due_rule:
                case DueRule.meter_only:
                    assert template.interval_meter is not None
                case DueRule.time_only:
                    assert template.interval_days is not None
                case DueRule.whichever_first:
                    assert template.interval_meter is not None
                    assert template.interval_days is not None

    def test_no_duplicate_service_types(self) -> None:
        keys = [t.service_type_key for t in CAR_SCHEDULE_TEMPLATES]
        assert len(keys) == len(set(keys))
