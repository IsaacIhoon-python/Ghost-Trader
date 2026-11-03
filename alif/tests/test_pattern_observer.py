from datetime import datetime, timedelta, timezone

from domain.candle import Candle
from domain.pattern_observation import PatternObservationSnapshot
from engines.pattern_observer_engine import PatternObserverEngine
from infrastructure.database.database import Database
from repositories.pattern_observation_repository import PatternObservationRepository
from reports.pattern_observer_report import PatternObserverReport


UTC = timezone.utc


def candles(count: int = 20) -> list[Candle]:
    start = datetime(2026, 1, 5, tzinfo=UTC)
    result = []
    for index in range(count):
        opening = 3000.0 + index
        close = opening + (0.5 if index % 2 == 0 else -0.25)
        result.append(Candle(start + timedelta(minutes=5 * index), opening, opening + 1, opening - 1, close))
    return result


def snapshot(cells) -> PatternObservationSnapshot:
    stamp = datetime(2026, 1, 5, 2, tzinfo=UTC)
    return PatternObservationSnapshot("pattern-1", "XAUUSD", "M5", stamp, stamp, 20, True, 0, cells, stamp)


def test_observer_uses_only_causal_atr_available_at_each_candle() -> None:
    cells = PatternObserverEngine(atr_period=3).observe(candles(10))

    assert sum(cell.observations for cell in cells) == 7
    assert all(cell.weekday == "MONDAY" for cell in cells)
    assert all(cell.utc_session == "ASIA" for cell in cells)


def test_pattern_snapshot_repository_is_idempotent() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = PatternObservationRepository(database.connection)
    value = snapshot(PatternObserverEngine(atr_period=3).observe(candles()))

    repository.save(value)
    repository.save(value)

    assert database.connection.execute("SELECT COUNT(*) FROM pattern_observation_snapshots").fetchone()[0] == 1
    assert repository.latest("XAUUSD", "M5") == value


def test_report_is_explicitly_descriptive_not_a_trade_signal() -> None:
    report = PatternObserverReport().render(snapshot(PatternObserverEngine(3).observe(candles())), min_observations=1)

    assert "Descriptive historical evidence only" in report
    assert "no trade signal" in report
