from zoneinfo import ZoneInfo

from domain.enums import LiquidityType
from engines.daily_liquidity_engine import _period_levels
from domain.market_state import MarketState


class WeeklyLiquidityEngine:
    """Emit levels from weeks completed before the current session ISO week."""

    def detect(
        self,
        state: MarketState,
        lookback_weeks: int = 8,
        timezone_name: str = "America/New_York",
    ):
        if lookback_weeks < 1:
            raise ValueError("Weekly liquidity lookback must be positive.")
        tz = ZoneInfo(timezone_name)
        groups: dict[tuple[int, int], list] = {}
        for candle in state.candles:
            iso = candle.timestamp.astimezone(tz).isocalendar()
            groups.setdefault((iso.year, iso.week), []).append(candle)
        completed_weeks = sorted(groups)[:-1][-lookback_weeks:]
        levels = []
        for year_week in completed_weeks:
            candles = groups[year_week]
            label = f"{year_week[0]}-W{year_week[1]:02d}"
            levels.extend(
                _period_levels(
                    state,
                    "W",
                    label,
                    candles[-1].timestamp,
                    max(c.high for c in candles),
                    min(c.low for c in candles),
                    LiquidityType.WEEKLY_HIGH,
                    LiquidityType.WEEKLY_LOW,
                )
            )
        return levels
