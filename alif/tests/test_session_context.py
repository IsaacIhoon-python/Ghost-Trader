from datetime import datetime, timezone

import pytest

from engines.crt_engine import CRTConfig
from engines.session_context_engine import SessionContextEngine
from reports.session_context_report import SessionContextReport


def test_london_reference_uses_london_summer_time() -> None:
    context = SessionContextEngine(CRTConfig()).assess(datetime(2026, 7, 1, 7, 30, tzinfo=timezone.utc))

    london, new_york = context.windows
    assert london.active
    assert london.local_time.hour == 8
    assert not new_york.active


def test_new_york_window_uses_new_york_winter_time() -> None:
    context = SessionContextEngine(CRTConfig()).assess(datetime(2026, 1, 1, 13, 30, tzinfo=timezone.utc))

    london, new_york = context.windows
    assert not london.active
    assert new_york.active
    assert new_york.local_time.hour == 8
    assert "NEW_YORK_MANIPULATION" in SessionContextReport().render(context)


def test_rejects_naive_as_of_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        SessionContextEngine(CRTConfig()).assess(datetime(2026, 1, 1, 8, 0))
