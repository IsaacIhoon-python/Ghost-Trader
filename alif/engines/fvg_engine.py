from domain.candle import Candle
from domain.enums import TradeDirection
from domain.fvg import FairValueGap


class FVGEngine:
    """Detect three-candle fair-value gaps from already closed candles."""

    def at(self, candles: tuple[Candle, ...], index: int) -> FairValueGap | None:
        if index < 2:
            return None
        first, current = candles[index - 2], candles[index]
        if current.low > first.high:
            return FairValueGap(
                direction=TradeDirection.LONG,
                lower=first.high,
                upper=current.low,
                formed_at=current.timestamp,
                source_index=index,
            )
        if current.high < first.low:
            return FairValueGap(
                direction=TradeDirection.SHORT,
                lower=current.high,
                upper=first.low,
                formed_at=current.timestamp,
                source_index=index,
            )
        return None
