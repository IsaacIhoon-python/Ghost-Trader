from domain.atr import ATRResult
from domain.enums import VolatilityState
from domain.candle import Candle


class ATREngine:

    def calculate(
        self,
        candles: list[Candle],
        period: int = 14
    ) -> ATRResult:

        if len(candles) < period + 1:
            raise ValueError(
                "Not enough candles for ATR calculation."
            )

        true_ranges = []

        for i in range(1, len(candles)):

            current = candles[i]
            previous = candles[i - 1]

            tr = max(
                current.high - current.low,
                abs(current.high - previous.close),
                abs(current.low - previous.close)
            )

            true_ranges.append(tr)

        atr_value = (
            sum(true_ranges[-period:]) / period
        )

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
            volatility_state=state
        )