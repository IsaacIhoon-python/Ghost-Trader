from domain.atr import ATRResult
from domain.enums import VolatilityState
from domain.candle import Candle


class ATREngine:

    def wilder_values(self, candles: list[Candle], period: int = 14) -> list[float | None]:
        """Return Wilder ATR values aligned to each completed candle.

        Values before the first complete ATR window are ``None``.  This permits
        callers doing historical research to use only the volatility observable
        at a decision candle.
        """
        if period <= 0:
            raise ValueError("ATR period must be positive.")
        values: list[float | None] = [None] * len(candles)
        if len(candles) <= period:
            return values
        true_ranges = [
            max(
                candles[index].high - candles[index].low,
                abs(candles[index].high - candles[index - 1].close),
                abs(candles[index].low - candles[index - 1].close),
            )
            for index in range(1, len(candles))
        ]
        atr_value = sum(true_ranges[:period]) / period
        values[period] = atr_value
        for index in range(period + 1, len(candles)):
            atr_value = ((atr_value * (period - 1)) + true_ranges[index - 1]) / period
            values[index] = atr_value
        return values

    def calculate(
        self,
        candles: list[Candle],
        period: int = 14,
        end_index: int | None = None,
    ) -> ATRResult:
        """Calculate Wilder ATR using only candles up to ``end_index``.

        ``end_index`` makes historical research explicit and prevents a caller from
        accidentally using candles that occur after the decision point.
        """
        if period <= 0:
            raise ValueError("ATR period must be positive.")

        if end_index is None:
            end_index = len(candles) - 1

        if end_index >= len(candles) or end_index < period:
            raise ValueError(
                "Not enough candles for ATR calculation."
            )

        atr_value = self.wilder_values(candles[: end_index + 1], period)[end_index]
        assert atr_value is not None

        if atr_value < 2:
            state = VolatilityState.LOW

        elif atr_value < 5:
            state = VolatilityState.NORMAL

        elif atr_value < 10:
            state = VolatilityState.HIGH

        else:
            state = VolatilityState.EXTREME

        return ATRResult(
            value=atr_value,
            volatility_state=state,
            period=period,
            as_of=candles[end_index].timestamp,
        )
