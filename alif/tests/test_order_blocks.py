from datetime import datetime, timedelta, timezone

import pytest

from domain.candle import Candle
from domain.enums import OrderBlockStatus, TradeDirection
from engines.order_block_engine import OrderBlockEngine
from engines.order_block_lifecycle_engine import OrderBlockLifecycleEngine


def candle(index: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=5 * index),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=1,
    )


def test_bullish_order_block_is_confirmed_only_by_displacement_break() -> None:
    candles = (
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 101, 97, 98),
        candle(2, 98, 100, 97, 99),
        candle(3, 99, 105, 99, 104),
    )

    blocks = OrderBlockEngine().detect(candles, (1.0, 1.0, 1.0, 1.0), lookback_bars=3)

    assert len(blocks) == 1
    block = blocks[0]
    assert block.direction is TradeDirection.LONG
    assert (block.lower, block.upper) == (97, 101)
    assert block.source_index == 1
    assert block.confirmation_index == 3
    assert block.confirmed_at == candles[3].timestamp


def test_bearish_order_block_is_detected_symmetrically_and_ids_are_stable() -> None:
    candles = (
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 103, 99, 102),
        candle(2, 102, 103, 101, 102),
        candle(3, 102, 102, 96, 97),
    )

    engine = OrderBlockEngine()
    first = engine.detect(candles, (1.0, 1.0, 1.0, 1.0), lookback_bars=3)
    second = engine.detect(candles, (1.0, 1.0, 1.0, 1.0), lookback_bars=3)

    assert len(first) == 1
    assert first[0].direction is TradeDirection.SHORT
    assert (first[0].lower, first[0].upper) == (99, 103)
    assert first[0].order_block_id == second[0].order_block_id


def test_rejects_misaligned_atr_series() -> None:
    with pytest.raises(ValueError, match="same length"):
        OrderBlockEngine().detect((candle(0, 1, 1, 1, 1),), ())


def test_lifecycle_marks_first_revisit_as_mitigated_without_using_confirmation_candle() -> None:
    candles = (
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 101, 97, 98),
        candle(2, 98, 100, 97, 99),
        candle(3, 99, 105, 99, 104),
        candle(4, 104, 106, 100, 105),
    )
    block = OrderBlockEngine().detect(candles[:4], (1.0, 1.0, 1.0, 1.0), lookback_bars=3)[0]

    lifecycle = OrderBlockLifecycleEngine().evaluate([block], candles)[0]

    assert lifecycle.status is OrderBlockStatus.MITIGATED
    assert lifecycle.status_at == candles[4].timestamp


def test_lifecycle_prioritizes_invalidation_when_one_candle_crosses_the_whole_zone() -> None:
    candles = (
        candle(0, 100, 101, 99, 100),
        candle(1, 100, 101, 97, 98),
        candle(2, 98, 100, 97, 99),
        candle(3, 99, 105, 99, 104),
        candle(4, 104, 106, 96, 97),
    )
    block = OrderBlockEngine().detect(candles[:4], (1.0, 1.0, 1.0, 1.0), lookback_bars=3)[0]

    lifecycle = OrderBlockLifecycleEngine().evaluate([block], candles)[0]

    assert lifecycle.status is OrderBlockStatus.INVALIDATED
    assert lifecycle.status_at == candles[4].timestamp
