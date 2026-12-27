from collections.abc import Sequence

from domain.candle import Candle
from domain.market_state import MarketState
from engines.atr_engine import ATREngine
from engines.timezone_aware_session_engine import TimezoneAwareSessionEngine
from engines.swing_engine import SwingEngine


class MarketStateEngine:
    """Build an immutable snapshot from ascending, completed candles only."""

    def __init__(
        self,
        atr_engine: ATREngine | None = None,
        session_engine: TimezoneAwareSessionEngine | None = None,
        swing_engine: SwingEngine | None = None,
    ) -> None:
        self.atr_engine = atr_engine or ATREngine()
        self.session_engine = session_engine or TimezoneAwareSessionEngine()
        self.swing_engine = swing_engine or SwingEngine()

    def build(
        self,
        symbol: str,
        timeframe: str,
        candles: Sequence[Candle],
        atr_period: int = 14,
        swing_left_bars: int = 2,
        swing_right_bars: int = 2,
    ) -> MarketState:
        ordered = tuple(candles)
        if len(ordered) < atr_period + 1:
            raise ValueError("Not enough completed candles to build market state.")
        if any(left.timestamp >= right.timestamp for left, right in zip(ordered, ordered[1:])):
            raise ValueError("Candles must be strictly ordered by ascending UTC timestamp.")

        atr_values = self.atr_engine.wilder_values(list(ordered), period=atr_period)
        atr = self.atr_engine.calculate(list(ordered), period=atr_period)
        swings = self.swing_engine.detect(
            list(ordered),
            atr.value,
            left_bars=swing_left_bars,
            right_bars=swing_right_bars,
            symbol=symbol,
            timeframe=timeframe,
            atr_values=atr_values,
        )
        as_of = ordered[-1].timestamp
        return MarketState(
            symbol=symbol,
            timeframe=timeframe,
            as_of=as_of,
            candles=ordered,
            atr=atr,
            session=self.session_engine.determine_session(as_of),
            swings=tuple(swings),
            atr_values=tuple(atr_values),
        )
