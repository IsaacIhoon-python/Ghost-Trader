from datetime import datetime
from zoneinfo import ZoneInfo

from domain.candle import Candle
from domain.crt import PriceRange
from domain.enums import TradeDirection
from domain.sweep import LiquiditySweep


class SweepEngine:
    def find_crt_sweeps(
        self,
        candles: tuple[Candle, ...],
        daily_range: PriceRange,
        london_range: PriceRange,
        new_york_timezone: str,
        start_hour: int,
        end_hour: int,
    ) -> list[LiquiditySweep]:
        timezone = ZoneInfo(new_york_timezone)
        sweeps: list[LiquiditySweep] = []
        for index, candle in enumerate(candles):
            if candle.timestamp <= london_range.ended_at:
                continue
            local = candle.timestamp.astimezone(timezone)
            if not start_hour <= local.hour < end_hour:
                continue
            if candle.low < daily_range.low and candle.low < london_range.low and candle.close > max(
                daily_range.low, london_range.low
            ):
                sweeps.append(LiquiditySweep(TradeDirection.LONG, candle.timestamp, candle.low, index))
            elif candle.high > daily_range.high and candle.high > london_range.high and candle.close < min(
                daily_range.high, london_range.high
            ):
                sweeps.append(LiquiditySweep(TradeDirection.SHORT, candle.timestamp, candle.high, index))
        return sweeps
