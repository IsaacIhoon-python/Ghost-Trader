from datetime import datetime, timezone

from domain.research_snapshot import ResearchSnapshot
from infrastructure.database.database import Database
from repositories.research_snapshot_repository import ResearchSnapshotRepository
from reports.research_snapshot_report import ResearchSnapshotReport


STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


def snapshot(captured_at: datetime = STAMP) -> ResearchSnapshot:
    return ResearchSnapshot(
        "snapshot-1", "XAUUSD", "M5", STAMP, STAMP, 100, True, 0, 10, 0, 5, 2, -1.25, False, captured_at
    )


def test_snapshot_repository_upserts_same_completed_candle_snapshot() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ResearchSnapshotRepository(database.connection)

    repository.save(snapshot())
    repository.save(snapshot(datetime(2026, 1, 2, tzinfo=timezone.utc)))
    saved = repository.latest("XAUUSD", "M5")

    assert database.connection.execute("SELECT COUNT(*) FROM research_snapshots").fetchone()[0] == 1
    assert saved is not None
    assert saved.captured_at == datetime(2026, 1, 2, tzinfo=timezone.utc)


def test_snapshot_report_includes_validation_summary() -> None:
    report = ResearchSnapshotReport().render(snapshot())

    assert "forward_oos_closed=2" in report
    assert "verdict=NOT VALIDATED" in report
