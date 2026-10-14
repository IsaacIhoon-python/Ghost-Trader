from datetime import datetime, timedelta, timezone

from domain.candle import Candle
from domain.data_health import CandleGap, MarketDataHealth


_TIMEFRAME_INTERVALS = {
    "M5": timedelta(minutes=5),
    "M15": timedelta(minutes=15),
    "H1": timedelta(hours=1),
    "H4": timedelta(hours=4),
}


class MarketDataHealthEngine:
    """Assess completed MT5 candle inputs without making market-open claims."""

    def assess(
        self,
        symbol: str,
        timeframe: str,
        candles: tuple[Candle, ...],
        *,
        observed_at: datetime | None = None,
        max_staleness_intervals: int = 3,
    ) -> MarketDataHealth:
        if timeframe not in _TIMEFRAME_INTERVALS:
            raise ValueError(f"Unsupported timeframe for data-health checks: {timeframe}")
        if not candles:
            raise ValueError("At least one completed candle is required for data-health checks.")
        if max_staleness_intervals < 1:
            raise ValueError("max_staleness_intervals must be at least one.")
        if any(left.timestamp >= right.timestamp for left, right in zip(candles, candles[1:])):
            raise ValueError("Candles must be strictly ordered by ascending UTC timestamp.")

        interval = _TIMEFRAME_INTERVALS[timeframe]
        gaps = tuple(
            CandleGap(left.timestamp, right.timestamp, int((right.timestamp - left.timestamp) / interval) - 1)
            for left, right in zip(candles, candles[1:])
            if right.timestamp - left.timestamp > interval
        )
        observed = (observed_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        age = observed - candles[-1].timestamp
        return MarketDataHealth(
            symbol=symbol,
            timeframe=timeframe,
            candle_count=len(candles),
            first_completed_at=candles[0].timestamp,
            latest_completed_at=candles[-1].timestamp,
            expected_interval=interval,
            data_age=age,
            fresh=timedelta() <= age <= interval * max_staleness_intervals,
            gaps=gaps,
        )
