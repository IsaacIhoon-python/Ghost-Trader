from datetime import datetime, timezone

import pytest

from domain.enums import Session
from engines.timezone_aware_session_engine import TimezoneAwareSessionEngine


def test_overlap_tracks_london_and_new_york_daylight_saving_time() -> None:
    engine = TimezoneAwareSessionEngine()

    assert engine.determine_session(datetime(2026, 1, 7, 13, 30, tzinfo=timezone.utc)) is Session.OVERLAP
    assert engine.determine_session(datetime(2026, 7, 7, 12, 30, tzinfo=timezone.utc)) is Session.OVERLAP


def test_asia_and_single_session_windows_are_classified_from_local_market_hours() -> None:
    engine = TimezoneAwareSessionEngine()

    assert engine.determine_session(datetime(2026, 1, 7, 7, 30, tzinfo=timezone.utc)) is Session.ASIA
    assert engine.determine_session(datetime(2026, 1, 7, 9, 30, tzinfo=timezone.utc)) is Session.LONDON
    assert engine.determine_session(datetime(2026, 1, 7, 21, 30, tzinfo=timezone.utc)) is Session.NEW_YORK


def test_rejects_naive_timestamps() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        TimezoneAwareSessionEngine().determine_session(datetime(2026, 1, 1, 8))
