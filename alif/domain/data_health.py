from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True, slots=True)
class CandleGap:
    after: datetime
    before: datetime
    missing_bars: int


@dataclass(frozen=True, slots=True)
class MarketDataHealth:
    symbol: str
    timeframe: str
    candle_count: int
    first_completed_at: datetime
    latest_completed_at: datetime
    expected_interval: timedelta
    data_age: timedelta
    fresh: bool
    gaps: tuple[CandleGap, ...]

    @property
    def continuity_ok(self) -> bool:
        return not self.gaps

    @property
    def future_dated(self) -> bool:
        return self.data_age < timedelta()
