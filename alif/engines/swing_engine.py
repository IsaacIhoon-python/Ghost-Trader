from domain.swing import SwingPoint
from domain.enums import (
    SwingType,
    SwingClassification
)


class SwingEngine:

    def detect(
        self,
        candles,
        atr,
        session
    ) -> list[SwingPoint]:

        swings = []

        for i in range(2, len(candles) - 2):

            candle = candles[i]

            is_high = (
                candle.high > candles[i - 1].high
                and candle.high > candles[i - 2].high
                and candle.high > candles[i + 1].high
                and candle.high > candles[i + 2].high
            )

            is_low = (
                candle.low < candles[i - 1].low
                and candle.low < candles[i - 2].low
                and candle.low < candles[i + 1].low
                and candle.low < candles[i + 2].low
            )

            if not is_high and not is_low:
                continue

            if is_high:
                price = candle.high
                swing_type = SwingType.HIGH
            else:
                price = candle.low
                swing_type = SwingType.LOW

            strength = 1.0

            if atr > 0:
                strength = (
                    abs(
                        candles[i].close
                        -
                        candles[i - 1].close
                    )
                    / atr
                )

            if strength < 0.5:
                classification = (
                    SwingClassification.MINOR
                )

            elif strength < 1.5:
                classification = (
                    SwingClassification.INTERMEDIATE
                )

            else:
                classification = (
                    SwingClassification.MAJOR
                )

            swings.append(
                SwingPoint(
                    timestamp=candle.timestamp,
                    price=price,
                    swing_type=swing_type,
                    classification=classification,
                    strength=round(strength, 2),
                    session=session
                )
            )

        return swings