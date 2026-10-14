from domain.candle import Candle
from domain.enums import FairValueGapStatus, TradeDirection
from domain.fvg import FairValueGap, FairValueGapLifecycle


class FVGLifecycleEngine:
    """Classify FVG fill state using only candles following its formation."""

    def evaluate(self, gaps: list[FairValueGap], candles: tuple[Candle, ...]) -> list[FairValueGapLifecycle]:
        return [self._evaluate_gap(gap, candles) for gap in gaps]

    @staticmethod
    def _evaluate_gap(gap: FairValueGap, candles: tuple[Candle, ...]) -> FairValueGapLifecycle:
        partial_at = None
        for candle in candles[gap.source_index + 1 :]:
            if gap.direction is TradeDirection.LONG:
                if candle.low <= gap.lower:
                    return FairValueGapLifecycle(gap, FairValueGapStatus.FILLED, candle.timestamp)
                if candle.low < gap.upper and partial_at is None:
                    partial_at = candle.timestamp
            else:
                if candle.high >= gap.upper:
                    return FairValueGapLifecycle(gap, FairValueGapStatus.FILLED, candle.timestamp)
                if candle.high > gap.lower and partial_at is None:
                    partial_at = candle.timestamp
        if partial_at is not None:
            return FairValueGapLifecycle(gap, FairValueGapStatus.PARTIALLY_FILLED, partial_at)
        return FairValueGapLifecycle(gap, FairValueGapStatus.ACTIVE, None)
