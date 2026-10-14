from datetime import datetime, timedelta, timezone

import pytest

from engines.structure_freshness_engine import StructureFreshnessEngine


STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_applies_half_life_decay_and_marks_expiry() -> None:
    engine = StructureFreshnessEngine(half_life_hours=24, max_age_hours=48)

    fresh = engine.assess("one", "FVG", STAMP, STAMP + timedelta(hours=24))
    expired = engine.assess("two", "FVG", STAMP, STAMP + timedelta(hours=49))

    assert fresh.factor == 0.5
    assert not fresh.expired
    assert expired.expired


def test_rejects_assessment_before_formation() -> None:
    with pytest.raises(ValueError, match="before"):
        StructureFreshnessEngine().assess("one", "FVG", STAMP, STAMP - timedelta(seconds=1))
