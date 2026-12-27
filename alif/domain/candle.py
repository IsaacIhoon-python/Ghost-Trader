from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(slots=True)
class Candle:
    timestamp: datetime

    open: float
    high: float
    low: float
    close: float

    volume: float = 0.0
    spread: float = 0.0

    def __post_init__(self) -> None:
        """Keep all research inputs on one unambiguous UTC timeline."""
        if self.timestamp.tzinfo is None:
            raise ValueError("Candle timestamps must be timezone-aware UTC datetimes.")

        self.timestamp = self.timestamp.astimezone(timezone.utc)

        self.open = float(self.open)
        self.high = float(self.high)
        self.low = float(self.low)
        self.close = float(self.close)
        self.volume = float(self.volume)
        self.spread = float(self.spread)

        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise ValueError("Candle OHLC values are inconsistent.")

        if self.high < self.low:
            raise ValueError("Candle high cannot be below its low.")

    @property
    def body_size(self) -> float:
        return abs(self.close - self.open)

    @property
    def range_size(self) -> float:
        return self.high - self.low

    @property
    def upper_wick(self) -> float:
        return self.high - max(self.open, self.close)

    @property
    def lower_wick(self) -> float:
        return min(self.open, self.close) - self.low

    @property
    def bullish(self) -> bool:
        return self.close > self.open

    @property
    def bearish(self) -> bool:
        return self.close < self.open
