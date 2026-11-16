from datetime import datetime, timedelta, timezone

from domain.candle import Candle
from domain.enums import EventOutcomeStatus, LiquidityType, TradeDirection
from domain.liquidity import LiquidityLevel
from domain.liquidity_event import LiquidityEvent
from domain.trade import SimulatedTrade
from engines.oos_post_mortem_engine import OOSPostMortemEngine
from infrastructure.database.database import Database
from repositories.post_mortem_repository import PostMortemRepository
from reports.post_mortem_report import OOSPostMortemReport


UTC = timezone.utc


def candles() -> tuple[Candle, ...]:
    start = datetime(2026, 1, 5, tzinfo=UTC)
    return tuple(
        Candle(start + timedelta(minutes=5 * index), 3000 + index, 3002 + index, 2999 + index, 3001 + index)
        for index in range(12)
    )


def event(event_id: str, known_at: datetime, liquidity_id: str) -> LiquidityEvent:
    return LiquidityEvent(
        event_id, liquidity_id, "XAUUSD", "M5", TradeDirection.LONG,
        known_at, known_at, known_at, known_at, 3000, 2998, 3004,
        None, None, EventOutcomeStatus.TARGET, known_at, 0, 0, None, None, None,
    )


def level(liquidity_id: str, kind: LiquidityType) -> LiquidityLevel:
    return LiquidityLevel(liquidity_id, "XAUUSD", "M5", kind, 3000, candles()[0].timestamp, (), 1.0)


def trade(event_id: str, entered_at: datetime, pnl: float, outcome: str) -> SimulatedTrade:
    return SimulatedTrade(
        event_id, TradeDirection.LONG, entered_at, entered_at + timedelta(minutes=10),
        3000, 3004 if pnl > 0 else 2998, 2998, 3004, pnl, 0, pnl, 100, outcome,
    )


def study():
    data = candles()
    return OOSPostMortemEngine(atr_period=3).analyze(
        experiment_id="locked-v1",
        config_hash="a" * 64,
        oos_start_at=data[4].timestamp,
        candles=data,
        trades=(
            trade("train", data[3].timestamp, 8, "TARGET"),
            trade("loss", data[5].timestamp, -5, "STOP"),
            trade("win", data[7].timestamp, 9, "TARGET"),
        ),
        events=(
            event("train", data[3].timestamp, "high"),
            event("loss", data[5].timestamp, "low"),
            event("win", data[7].timestamp, "high"),
        ),
        levels=(level("high", LiquidityType.SWING_HIGH), level("low", LiquidityType.SWING_LOW)),
        captured_at=data[-1].timestamp,
    )


def test_post_mortem_uses_only_closed_trades_entered_after_locked_oos_start() -> None:
    value = study()

    assert value.closed_trades == 2
    assert value.net_pnl == 4
    assert value.expectancy == 2
    exit_buckets = {bucket.label: bucket for bucket in value.buckets if bucket.dimension == "EXIT"}
    assert exit_buckets["STOP"].closed_trades == 1
    assert exit_buckets["TARGET"].net_pnl == 9


def test_post_mortem_repository_is_idempotent_and_report_is_non_actionable() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = PostMortemRepository(database.connection)
    value = study()

    repository.save(value)
    repository.save(value)

    assert database.connection.execute("SELECT COUNT(*) FROM oos_post_mortem_studies").fetchone()[0] == 1
    assert repository.latest("locked-v1") == value
    report = OOSPostMortemReport().render(value)
    assert "does not change the failed experiment" in report
    assert "authorize execution" in report
