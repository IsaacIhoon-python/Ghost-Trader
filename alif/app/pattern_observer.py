"""Manual, read-only historical XAUUSD pattern observation command.

Run with: ``.\\.venv\\Scripts\\python.exe -m app.pattern_observer``
This module intentionally does not import LiquidityResearchService or order-routing code.
"""

from datetime import datetime, timezone
from hashlib import sha256

from app.bootstrap import Bootstrap
from domain.pattern_observation import PatternObservationSnapshot
from engines.market_data_health_engine import MarketDataHealthEngine
from engines.pattern_observer_engine import PatternObserverEngine
from infrastructure.mt5.connector import MT5Connector
from repositories.candle_archive_repository import CandleArchiveRepository
from repositories.pattern_observation_repository import PatternObservationRepository
from reports.candle_archive_report import CandleArchiveReport
from reports.market_data_health_report import MarketDataHealthReport
from reports.pattern_observer_report import PatternObserverReport


def main() -> None:
    bootstrap = Bootstrap()
    connector = None
    try:
        bootstrap.initialize()
        config = bootstrap.config
        symbol = config["trading"]["symbol"]
        timeframe = config["trading"]["timeframe"]
        observer_config = config.get("pattern_observer", {})
        history_bars = int(observer_config.get("history_bars", 250_000))
        min_observations = int(observer_config.get("min_observations", 30))
        if history_bars < 15:
            raise ValueError("pattern_observer.history_bars must be at least 15.")

        connector = MT5Connector(config.get("mt5", {}).get("terminal_path"))
        connector.initialize()
        downloaded_candles = connector.get_available_historical_candles(symbol, timeframe, history_bars)
        archive = CandleArchiveRepository(bootstrap.database.connection)
        ingest = archive.ingest(symbol, timeframe, downloaded_candles)
        candles = archive.candles(symbol, timeframe)
        coverage = archive.coverage(symbol, timeframe)
        assert coverage is not None
        health = MarketDataHealthEngine().assess(symbol, timeframe, tuple(candles))
        cells = PatternObserverEngine(config.get("atr", {}).get("period", 14)).observe(candles)
        snapshot = PatternObservationSnapshot(
            snapshot_id=_snapshot_id(symbol, timeframe, candles),
            symbol=symbol,
            timeframe=timeframe,
            as_of=candles[-1].timestamp,
            input_started_at=candles[0].timestamp,
            input_candle_count=len(candles),
            data_fresh=health.fresh,
            data_gap_count=len(health.gaps),
            cells=cells,
            captured_at=datetime.now(timezone.utc),
        )
        PatternObservationRepository(bootstrap.database.connection).save(snapshot)
        print(CandleArchiveReport().render(ingest, coverage))
        print()
        print(MarketDataHealthReport().render(health))
        print()
        print(PatternObserverReport().render(snapshot, min_observations))
    finally:
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()


def _snapshot_id(symbol: str, timeframe: str, candles) -> str:
    raw = "|".join((symbol, timeframe, candles[0].timestamp.isoformat(), candles[-1].timestamp.isoformat(), str(len(candles))))
    return sha256(raw.encode("utf-8")).hexdigest()[:24]


if __name__ == "__main__":
    main()
