from datetime import datetime, timedelta, timezone

import pytest

from domain.candle import Candle
from domain.data_health import DataGapKind
from engines.market_data_health_engine import MarketDataHealthEngine
from reports.market_data_health_report import MarketDataHealthReport


def candle(minutes: int) -> Candle:
    return Candle(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=minutes),
        open=100, high=101, low=99, close=100, volume=1,
    )


def test_reports_contiguous_fresh_completed_candles() -> None:
    health = MarketDataHealthEngine().assess(
        "XAUUSD", "M5", (candle(0), candle(5), candle(10)), observed_at=candle(12).timestamp
    )

    assert health.continuity_ok
    assert health.fresh
    assert health.data_age == timedelta(minutes=2)
    assert "continuity=OK" in MarketDataHealthReport().render(health)


def test_reports_missing_bar_gaps_and_staleness_without_claiming_market_closed() -> None:
    health = MarketDataHealthEngine().assess(
        "XAUUSD", "M5", (candle(0), candle(15)), observed_at=candle(35).timestamp
    )

    assert not health.continuity_ok
    assert health.gaps[0].missing_bars == 2
    assert health.gaps[0].kind is DataGapKind.UNEXPECTED
    assert not health.fresh
    report = MarketDataHealthReport().render(health)
    assert "continuity=GAPS" in report
    assert "not a broker market calendar" in report


def test_rejects_unordered_candles() -> None:
    with pytest.raises(ValueError, match="strictly ordered"):
        MarketDataHealthEngine().assess("XAUUSD", "M5", (candle(5), candle(0)))


def test_future_dated_broker_candle_is_not_considered_fresh() -> None:
    health = MarketDataHealthEngine().assess(
        "XAUUSD", "M5", (candle(0),), observed_at=candle(-5).timestamp
    )

    assert health.future_dated
    assert not health.fresh
    assert "FUTURE-DATED" in MarketDataHealthReport().render(health)


def test_classifies_weekend_and_repeated_same_time_gaps_without_hiding_unexpected_gaps() -> None:
    candles = (
        Candle(datetime(2026, 1, 2, 20, 55, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 4, 22, 5, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 5, 20, 55, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 5, 22, 5, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 6, 20, 55, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 6, 22, 5, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 7, 20, 55, tzinfo=timezone.utc), 100, 101, 99, 100),
        Candle(datetime(2026, 1, 7, 22, 5, tzinfo=timezone.utc), 100, 101, 99, 100),
    )

    health = MarketDataHealthEngine().assess("XAUUSD", "M5", candles, observed_at=candles[-1].timestamp)

    assert any(gap.kind is DataGapKind.WEEKEND for gap in health.gaps)
    assert sum(gap.kind is DataGapKind.RECURRING for gap in health.gaps) == 3
    assert health.unexpected_gap_count > 0
