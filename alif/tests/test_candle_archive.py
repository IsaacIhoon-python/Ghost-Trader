from datetime import datetime, timedelta, timezone

from domain.candle import Candle
from infrastructure.database.database import Database
from repositories.candle_archive_repository import CandleArchiveRepository


UTC = timezone.utc
STAMP = datetime(2026, 1, 1, tzinfo=UTC)


def candles() -> list[Candle]:
    return [
        Candle(STAMP + timedelta(minutes=5 * index), 3000 + index, 3001 + index, 2999 + index, 3000.5 + index)
        for index in range(3)
    ]


def repository() -> CandleArchiveRepository:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    return CandleArchiveRepository(database.connection)


def test_archive_is_idempotent_and_preserves_completed_history() -> None:
    archive = repository()

    first = archive.ingest("XAUUSD", "M5", candles(), ingested_at=STAMP)
    second = archive.ingest("XAUUSD", "M5", candles(), ingested_at=STAMP + timedelta(days=1))
    coverage = archive.coverage("XAUUSD", "M5")

    assert (first.inserted_count, second.inserted_count, second.already_archived_count) == (3, 0, 3)
    assert coverage is not None
    assert coverage.candle_count == 3
    assert archive.candles("XAUUSD", "M5") == candles()


def test_archive_records_broker_revision_without_rewriting_first_seen_candle() -> None:
    archive = repository()
    archive.ingest("XAUUSD", "M5", candles(), ingested_at=STAMP)
    revised = candles()
    revised[1] = Candle(revised[1].timestamp, 3001, 3003, 3000, 3002)

    result = archive.ingest("XAUUSD", "M5", revised, ingested_at=STAMP + timedelta(days=1))
    coverage = archive.coverage("XAUUSD", "M5")

    assert result.revision_count == 1
    assert archive.candles("XAUUSD", "M5")[1] == candles()[1]
    assert coverage is not None
    assert coverage.revision_count == 1


def test_archive_does_not_repeat_an_already_audited_broker_revision() -> None:
    archive = repository()
    archive.ingest("XAUUSD", "M5", candles(), ingested_at=STAMP)
    revised = candles()
    revised[1] = Candle(revised[1].timestamp, 3001, 3003, 3000, 3002)

    first = archive.ingest("XAUUSD", "M5", revised, ingested_at=STAMP + timedelta(days=1))
    second = archive.ingest("XAUUSD", "M5", revised, ingested_at=STAMP + timedelta(days=2))

    assert (first.revision_count, second.revision_count) == (1, 0)


def test_archive_coerces_numpy_scalars_to_sqlite_real_without_false_revisions() -> None:
    import numpy as np

    archive = repository()
    numpy_candles = [
        Candle(
            STAMP + timedelta(minutes=5 * index),
            np.float64(3000 + index),
            np.float64(3001 + index),
            np.float64(2999 + index),
            np.float64(3000.5 + index),
            volume=np.uint64(459 + index),
            spread=np.int32(17),
        )
        for index in range(3)
    ]

    first = archive.ingest("XAUUSD", "M5", numpy_candles, ingested_at=STAMP)
    second = archive.ingest("XAUUSD", "M5", numpy_candles, ingested_at=STAMP + timedelta(days=1))
    types = archive.connection.execute(
        "SELECT DISTINCT typeof(open), typeof(volume), typeof(spread) FROM market_candle_archive"
    ).fetchall()

    assert (first.inserted_count, second.inserted_count, second.revision_count) == (3, 0, 0)
    assert [(row[0], row[1], row[2]) for row in types] == [("real", "real", "real")]
    loaded = archive.candles("XAUUSD", "M5")
    assert all(type(c.volume) is float and type(c.spread) is float for c in loaded)
