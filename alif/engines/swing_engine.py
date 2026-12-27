from hashlib import sha256

from domain.candle import Candle
from domain.swing import SwingPoint
from domain.enums import (
    SwingType,
    SwingClassification
)


class SwingEngine:

    def detect(
        self,
        candles: list[Candle],
        atr: float,
        left_bars: int = 2,
        right_bars: int = 2,
        symbol: str = "",
        timeframe: str = "",
        atr_values: list[float | None] | None = None,
    ) -> list[SwingPoint]:
        """Return confirmed pivots only; the final ``right_bars`` cannot qualify."""
        if left_bars < 1 or right_bars < 1:
            raise ValueError("Swing confirmation needs at least one bar on each side.")

        swings = []

        for i in range(left_bars, len(candles) - right_bars):

            candle = candles[i]

            is_high = (
                all(candle.high > candles[j].high for j in range(i - left_bars, i))
                and all(candle.high > candles[j].high for j in range(i + 1, i + right_bars + 1))
            )

            is_low = (
                all(candle.low < candles[j].low for j in range(i - left_bars, i))
                and all(candle.low < candles[j].low for j in range(i + 1, i + right_bars + 1))
            )

            if not is_high and not is_low:
                continue

            if is_high:
                price = candle.high
                swing_type = SwingType.HIGH
            else:
                price = candle.low
                swing_type = SwingType.LOW

            session = self._session_for(candle)
            swing_id = self._stable_id(candle, swing_type, price, symbol, timeframe)

            strength = 1.0

            confirmed_at_index = i + right_bars
            causal_atr = atr if atr_values is None else atr_values[confirmed_at_index]
            if causal_atr is not None and causal_atr > 0:
                strength = (
                    abs(
                        candles[i].close
                        -
                        candles[i - 1].close
                    )
                    / causal_atr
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
                    swing_id=swing_id,
                    timestamp=candle.timestamp,
                    confirmed_at=candles[confirmed_at_index].timestamp,
                    price=price,
                    swing_type=swing_type,
                    classification=classification,
                    strength=round(strength, 2),
                    session=session
                )
            )

        return swings

    @staticmethod
    def _session_for(candle: Candle):
        from engines.timezone_aware_session_engine import TimezoneAwareSessionEngine

        return TimezoneAwareSessionEngine().determine_session(candle.timestamp)

    @staticmethod
    def _stable_id(
        candle: Candle, swing_type: SwingType, price: float, symbol: str, timeframe: str
    ) -> str:
        payload = (
            f"{symbol}|{timeframe}|{candle.timestamp.isoformat()}|"
            f"{swing_type.value}|{price:.10f}"
        )
        return sha256(payload.encode("utf-8")).hexdigest()[:24]
