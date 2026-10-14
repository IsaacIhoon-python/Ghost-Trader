from datetime import datetime, timedelta, timezone

import pytest

from domain.candle import Candle
from domain.enums import FairValueGapStatus, TradeDirection
from domain.fvg import FairValueGap
from engines.fvg_lifecycle_engine import FVGLifecycleEngine
from engines.fvg_quality_engine import FVGQualityEngine


def candle(index: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=index * 5),
        open=open_, high=high, low=low, close=close, volume=1,
    )


def bullish_gap() -> FairValueGap:
    return FairValueGap(TradeDirection.LONG, 100, 102, candle(2, 103, 104, 102, 103).timestamp, 2)


def test_lifecycle_marks_partial_fill_without_using_formation_candle() -> None:
    candles = (
        candle(0, 99, 100, 98, 99),
        candle(1, 100, 101, 99, 100),
        candle(2, 103, 104, 102, 103),
        candle(3, 103, 104, 101, 103),
    )

    result = FVGLifecycleEngine().evaluate([bullish_gap()], candles)[0]

    assert result.status is FairValueGapStatus.PARTIALLY_FILLED
    assert result.status_at == candles[3].timestamp


def test_lifecycle_reports_full_fill_after_a_partial_fill() -> None:
    candles = (
        candle(0, 99, 100, 98, 99),
        candle(1, 100, 101, 99, 100),
        candle(2, 103, 104, 102, 103),
        candle(3, 103, 104, 101, 103),
        candle(4, 103, 104, 99, 100),
    )

    result = FVGLifecycleEngine().evaluate([bullish_gap()], candles)[0]

    assert result.status is FairValueGapStatus.FILLED
    assert result.status_at == candles[4].timestamp


def test_quality_is_atr_normalized_and_bounded() -> None:
    quality = FVGQualityEngine.assess(bullish_gap(), 2.0)

    assert quality.width_atr == 1.0
    assert 0 < quality.score < 1


def test_quality_rejects_nonpositive_atr() -> None:
    with pytest.raises(ValueError, match="positive"):
        FVGQualityEngine.assess(bullish_gap(), 0)
