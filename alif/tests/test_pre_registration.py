from datetime import datetime, timezone

import pytest

from app.pre_register_swing_high_candidate import next_m5_boundary
from domain.pre_registration import PreRegistration
from infrastructure.database.database import Database
from repositories.pre_registration_repository import PreRegistrationRepository
from reports.pre_registration_report import PreRegistrationReport


UTC = timezone.utc


def registration(config_hash: str = "a" * 64) -> PreRegistration:
    stamp = datetime(2026, 1, 1, 12, tzinfo=UTC)
    return PreRegistration("candidate-v1", "parent-v1", "study-v1", config_hash, "{}", stamp, 30, 0.0, "test", stamp)


def test_future_m5_boundary_never_includes_the_current_candle() -> None:
    assert next_m5_boundary(datetime(2026, 1, 1, 12, 0, tzinfo=UTC)) == datetime(2026, 1, 1, 12, 5, tzinfo=UTC)
    assert next_m5_boundary(datetime(2026, 1, 1, 12, 3, 59, tzinfo=UTC)) == datetime(2026, 1, 1, 12, 5, tzinfo=UTC)


def test_pre_registration_is_idempotent_and_rejects_a_changed_protocol() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = PreRegistrationRepository(database.connection)
    value = registration()

    assert repository.lock_or_get(value) == value
    assert repository.lock_or_get(value) == value
    with pytest.raises(ValueError, match="different protocol"):
        repository.lock_or_get(registration("b" * 64))
    assert "Execution remains disabled" in PreRegistrationReport().render(value)
