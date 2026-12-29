from domain.candle import Candle
from domain.enums import StructureType, TradeDirection
from domain.structure import StructureBreak


class StructureEngine:
    """Conservative, causal three-candle break-of-structure confirmation."""

    def first_break_after(
        self,
        candles: tuple[Candle, ...],
        sweep_index: int,
        direction: TradeDirection,
        atr: float,
        displacement_atr: float,
        end_index: int | None = None,
    ) -> StructureBreak | None:
        start = max(sweep_index + 1, 3)
        stop = len(candles) if end_index is None else min(len(candles), end_index + 1)
        for index in range(start, stop):
            candle = candles[index]
            previous = candles[index - 3 : index]
            displacement = candle.body_size >= atr * displacement_atr
            if direction is TradeDirection.LONG:
                broken = candle.close > max(item.high for item in previous)
            else:
                broken = candle.close < min(item.low for item in previous)
            if displacement and broken:
                return StructureBreak(
                    direction=direction,
                    structure_type=StructureType.THREE_CANDLE_BOS,
                    confirmed_at=candle.timestamp,
                    price=candle.close,
                    source_index=index,
                )
        return None
