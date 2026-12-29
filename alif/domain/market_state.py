from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime

from domain.atr import ATRResult
from domain.candle import Candle
from domain.enums import Session
from domain.swing import SwingPoint


@dataclass(frozen=True, slots=True)
class MarketState:
    """A point-in-time snapshot composed only from completed candles."""

    symbol: str
    timeframe: str
    as_of: datetime
    candles: tuple[Candle, ...]
    atr: ATRResult
    session: Session
    swings: tuple[SwingPoint, ...]
    atr_values: tuple[float | None, ...] = ()

    def causal_atr_at(self, timestamp: datetime) -> float | None:
        """Return the Wilder ATR observable at or before ``timestamp``.

        When a full ``atr_values`` series is attached, lookups never peek into
        future candles and return ``None`` before warmup completes. Synthetic
        fixtures that omit ``atr_values`` fall back to ``self.atr.value``.
        """
        if not self.atr_values:
            return self.atr.value
        idx = bisect_right([candle.timestamp for candle in self.candles], timestamp) - 1
        return None if idx < 0 else self.atr_values[idx]
