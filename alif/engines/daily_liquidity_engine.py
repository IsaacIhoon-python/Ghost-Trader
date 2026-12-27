from hashlib import sha256
from zoneinfo import ZoneInfo

from domain.enums import LiquidityStatus, LiquidityType
from domain.liquidity import LiquidityLevel
from domain.market_state import MarketState


class DailyLiquidityEngine:
    """Emit high/low levels from days completed before the current session day."""

    def detect(
        self,
        state: MarketState,
        lookback_days: int = 5,
        timezone_name: str = "America/New_York",
    ) -> list[LiquidityLevel]:
        if lookback_days < 1:
            raise ValueError("Daily liquidity lookback must be positive.")
        tz = ZoneInfo(timezone_name)
        groups: dict[object, list] = {}
        for candle in state.candles:
            groups.setdefault(candle.timestamp.astimezone(tz).date(), []).append(candle)
        completed_days = sorted(groups)[:-1][-lookback_days:]
        levels: list[LiquidityLevel] = []
        for day in completed_days:
            candles = groups[day]
            created_at = candles[-1].timestamp
            levels.extend(
                _period_levels(
                    state,
                    "D",
                    day.isoformat(),
                    created_at,
                    max(c.high for c in candles),
                    min(c.low for c in candles),
                    LiquidityType.DAILY_HIGH,
                    LiquidityType.DAILY_LOW,
                )
            )
        return levels


def _period_levels(state, prefix, label, created_at, high, low, high_type, low_type):
    def build(level_type, price):
        raw = f"{state.symbol}|{state.timeframe}|{prefix}|{label}|{level_type.value}"
        return LiquidityLevel(
            liquidity_id=sha256(raw.encode()).hexdigest()[:24],
            symbol=state.symbol,
            timeframe=state.timeframe,
            liquidity_type=level_type,
            price=price,
            created_at=created_at,
            confirmed_at=created_at,
            source_swing_ids=(),
            strength=1.0,
            status=LiquidityStatus.ACTIVE,
        )
    return [build(high_type, high), build(low_type, low)]
