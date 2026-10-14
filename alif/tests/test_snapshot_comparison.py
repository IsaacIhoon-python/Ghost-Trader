from datetime import datetime, timedelta, timezone

import pytest

from domain.research_snapshot import ResearchSnapshot
from infrastructure.database.database import Database
from repositories.research_snapshot_repository import ResearchSnapshotRepository
from reports.snapshot_comparison_report import SnapshotComparisonReport
from research.snapshot_comparison import compare_snapshots


STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


def snapshot(snapshot_id: str, at: datetime, liquidity: int = 10, events: int = 5, oos: int = 2) -> ResearchSnapshot:
    return ResearchSnapshot(
        snapshot_id, "XAUUSD", "M5", at, STAMP, 10000, True, 1, liquidity, 0, events, oos, 1.5, False, at
    )


def test_comparison_calculates_observation_deltas() -> None:
    comparison = compare_snapshots(snapshot("old", STAMP), snapshot("new", STAMP + timedelta(minutes=5), 13, 7, 3))

    assert comparison.liquidity_level_delta == 3
    assert comparison.event_delta == 2
    assert comparison.oos_closed_trade_delta == 1
    report = SnapshotComparisonReport().render(comparison)
    assert "forward_oos_closed=+1" in report
    assert "rolling input window" in report


def test_repository_finds_the_latest_earlier_snapshot() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ResearchSnapshotRepository(database.connection)
    old = snapshot("old", STAMP)
    newest = snapshot("newest", STAMP + timedelta(minutes=10))
    current = snapshot("current", STAMP + timedelta(minutes=15))
    repository.save(old)
    repository.save(newest)

    assert repository.latest_before(current) == newest


def test_rejects_wrong_order_or_incompatible_snapshots() -> None:
    with pytest.raises(ValueError, match="strictly newer"):
        compare_snapshots(snapshot("same", STAMP), snapshot("same2", STAMP))
