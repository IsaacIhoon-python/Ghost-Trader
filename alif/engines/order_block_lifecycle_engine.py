from domain.candle import Candle
from domain.enums import OrderBlockStatus, TradeDirection
from domain.order_block import OrderBlock, OrderBlockLifecycle


class OrderBlockLifecycleEngine:
    """Classify order blocks using only candles after their confirmation."""

    def evaluate(self, blocks: list[OrderBlock], candles: tuple[Candle, ...]) -> list[OrderBlockLifecycle]:
        return [self._evaluate_block(block, candles) for block in blocks]

    @staticmethod
    def _evaluate_block(block: OrderBlock, candles: tuple[Candle, ...]) -> OrderBlockLifecycle:
        for candle in candles[block.confirmation_index + 1 :]:
            if block.direction is TradeDirection.LONG:
                if candle.low <= block.lower:
                    return OrderBlockLifecycle(block, OrderBlockStatus.INVALIDATED, candle.timestamp)
                if candle.low <= block.upper:
                    return OrderBlockLifecycle(block, OrderBlockStatus.MITIGATED, candle.timestamp)
            else:
                if candle.high >= block.upper:
                    return OrderBlockLifecycle(block, OrderBlockStatus.INVALIDATED, candle.timestamp)
                if candle.high >= block.lower:
                    return OrderBlockLifecycle(block, OrderBlockStatus.MITIGATED, candle.timestamp)
        return OrderBlockLifecycle(block, OrderBlockStatus.ACTIVE, None)
