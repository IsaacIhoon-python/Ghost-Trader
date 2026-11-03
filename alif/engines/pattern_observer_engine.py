from collections import defaultdict
from collections.abc import Sequence

from domain.candle import Candle
from domain.enums import VolatilityState
from domain.pattern_observation import PatternCell
from engines.atr_engine import ATREngine
from engines.session_engine import SessionEngine


class PatternObserverEngine:
    """Build completed-candle descriptive statistics without trade decisions."""

    def __init__(self, atr_period: int = 14) -> None:
        if atr_period <= 0:
            raise ValueError("atr_period must be positive.")
        self.atr_period = atr_period
        self.atr_engine = ATREngine()
        self.session_engine = SessionEngine()

    def observe(self, candles: Sequence[Candle]) -> tuple[PatternCell, ...]:
        if not candles:
            raise ValueError("At least one completed candle is required.")
        if any(left.timestamp >= right.timestamp for left, right in zip(candles, candles[1:])):
            raise ValueError("Candles must be strictly ordered by ascending UTC timestamp.")

        aggregates: dict[tuple[str, str, str], dict[str, float]] = defaultdict(
            lambda: {
                "observations": 0.0,
                "bullish": 0.0,
                "bearish": 0.0,
                "flat": 0.0,
                "normalized_range": 0.0,
                "normalized_body": 0.0,
            }
        )
        atr_values = self.atr_engine.wilder_values(list(candles), self.atr_period)
        for candle, atr in zip(candles, atr_values):
            if atr is None or atr <= 0:
                continue
            volatility = self._volatility_state(atr)
            key = (
                self.session_engine.determine_session(candle.timestamp).value,
                candle.timestamp.strftime("%A").upper(),
                volatility.value,
            )
            aggregate = aggregates[key]
            aggregate["observations"] += 1
            aggregate["normalized_range"] += candle.range_size / atr
            aggregate["normalized_body"] += (candle.close - candle.open) / atr
            if candle.bullish:
                aggregate["bullish"] += 1
            elif candle.bearish:
                aggregate["bearish"] += 1
            else:
                aggregate["flat"] += 1

        return tuple(
            PatternCell(
                utc_session=session,
                weekday=weekday,
                volatility_state=volatility,
                observations=int(values["observations"]),
                bullish_count=int(values["bullish"]),
                bearish_count=int(values["bearish"]),
                flat_count=int(values["flat"]),
                directional_balance=(values["bullish"] - values["bearish"]) / values["observations"],
                mean_normalized_range=values["normalized_range"] / values["observations"],
                mean_normalized_body=values["normalized_body"] / values["observations"],
            )
            for (session, weekday, volatility), values in sorted(aggregates.items())
        )

    @staticmethod
    def _volatility_state(atr: float) -> VolatilityState:
        if atr < 2:
            return VolatilityState.LOW
        if atr < 5:
            return VolatilityState.NORMAL
        if atr < 10:
            return VolatilityState.HIGH
        return VolatilityState.EXTREME
