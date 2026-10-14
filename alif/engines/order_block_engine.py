from hashlib import sha256

from domain.candle import Candle
from domain.enums import TradeDirection
from domain.order_block import OrderBlock


class OrderBlockEngine:
    """Detect simple displacement-confirmed order blocks from closed candles.

    A bullish block is the most recent bearish candle before a bullish,
    ATR-sized close above the preceding lookback high.  A bearish block is the
    symmetric case.  Confirmation happens only on the displacement candle, so
    the detector can be used in a causal replay.
    """

    def detect(
        self,
        candles: tuple[Candle, ...],
        atr_values: tuple[float, ...],
        *,
        displacement_atr: float = 1.0,
        lookback_bars: int = 3,
        search_back_bars: int = 6,
    ) -> list[OrderBlock]:
        if len(candles) != len(atr_values):
            raise ValueError("candles and atr_values must have the same length.")
        if displacement_atr <= 0 or lookback_bars < 1 or search_back_bars < 1:
            raise ValueError("order-block detection parameters must be positive.")

        blocks: list[OrderBlock] = []
        start = max(lookback_bars, 1)
        for index in range(start, len(candles)):
            candle = candles[index]
            atr = atr_values[index]
            if atr <= 0 or candle.body_size < atr * displacement_atr:
                continue

            previous = candles[index - lookback_bars : index]
            direction: TradeDirection | None = None
            if candle.close > max(item.high for item in previous) and candle.close > candle.open:
                direction = TradeDirection.LONG
            elif candle.close < min(item.low for item in previous) and candle.close < candle.open:
                direction = TradeDirection.SHORT
            if direction is None:
                continue

            source_index = self._last_opposing_candle(candles, index, direction, search_back_bars)
            if source_index is None:
                continue
            source = candles[source_index]
            blocks.append(self._build(source, source_index, candle, index, direction))
        return blocks

    @staticmethod
    def _last_opposing_candle(
        candles: tuple[Candle, ...], index: int, direction: TradeDirection, search_back_bars: int
    ) -> int | None:
        first_index = max(0, index - search_back_bars)
        for source_index in range(index - 1, first_index - 1, -1):
            source = candles[source_index]
            if direction is TradeDirection.LONG and source.close < source.open:
                return source_index
            if direction is TradeDirection.SHORT and source.close > source.open:
                return source_index
        return None

    @staticmethod
    def _build(
        source: Candle,
        source_index: int,
        confirmation: Candle,
        confirmation_index: int,
        direction: TradeDirection,
    ) -> OrderBlock:
        raw = "|".join((direction.value, source.timestamp.isoformat(), confirmation.timestamp.isoformat()))
        return OrderBlock(
            order_block_id=sha256(raw.encode("utf-8")).hexdigest()[:24],
            direction=direction,
            lower=source.low,
            upper=source.high,
            formed_at=source.timestamp,
            confirmed_at=confirmation.timestamp,
            source_index=source_index,
            confirmation_index=confirmation_index,
        )
