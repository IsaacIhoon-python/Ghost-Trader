from dataclasses import dataclass, replace

from domain.liquidity_report import LiquidityReport
from domain.market_state import MarketState
from engines.cluster_engine import ClusterEngine
from engines.daily_liquidity_engine import DailyLiquidityEngine
from engines.equal_high_engine import EqualHighEngine
from engines.equal_low_engine import EqualLowEngine
from engines.freshness_engine import FreshnessEngine
from engines.weekly_liquidity_engine import WeeklyLiquidityEngine


@dataclass(frozen=True, slots=True)
class LiquidityConfig:
    equal_tolerance_atr: float = 0.15
    cluster_distance_atr: float = 0.25
    freshness_half_life_hours: float = 168.0
    daily_lookback_days: int = 5
    weekly_lookback_weeks: int = 8
    strength_weight: float = 0.40
    freshness_weight: float = 0.35
    cluster_weight: float = 0.25
    strength_cap: float = 3.0
    cluster_strength_cap: float = 5.0

    def __post_init__(self) -> None:
        if min(self.strength_weight, self.freshness_weight, self.cluster_weight) < 0:
            raise ValueError("Scoring weights cannot be negative.")
        if round(self.strength_weight + self.freshness_weight + self.cluster_weight, 9) != 1:
            raise ValueError("Scoring weights must sum to 1.")


class LiquidityEngine:
    def __init__(self, config: LiquidityConfig | None = None) -> None:
        self.config = config or LiquidityConfig()
        self.equal_highs = EqualHighEngine()
        self.equal_lows = EqualLowEngine()
        self.daily = DailyLiquidityEngine()
        self.weekly = WeeklyLiquidityEngine()
        self.cluster_engine = ClusterEngine()
        self.freshness = FreshnessEngine()

    def build(self, state: MarketState) -> LiquidityReport:
        levels = self._swing_levels(state)
        levels += self.equal_highs.detect(state, self.config.equal_tolerance_atr)
        levels += self.equal_lows.detect(state, self.config.equal_tolerance_atr)
        levels += self.daily.detect(state, self.config.daily_lookback_days)
        levels += self.weekly.detect(state, self.config.weekly_lookback_weeks)
        atr_at = self._build_atr_lookup(state) if state.atr_values else None
        levels, clusters = self.cluster_engine.cluster(
            levels,
            state.atr.value,
            self.config.cluster_distance_atr,
            atr_at=atr_at,
        )
        scored = [self._score(level, state) for level in levels]
        return LiquidityReport(levels=tuple(scored), clusters=tuple(clusters))

    @staticmethod
    def _build_atr_lookup(state: MarketState):
        from bisect import bisect_right

        timestamps = [c.timestamp for c in state.candles]
        atr_values = state.atr_values
        cache: dict[object, float | None] = {}

        def lookup(ts):
            if ts in cache:
                return cache[ts]
            idx = bisect_right(timestamps, ts) - 1
            val = None if idx < 0 else atr_values[idx]
            cache[ts] = val
            return val

        return lookup

    @staticmethod
    def _swing_levels(state):
        from hashlib import sha256
        from domain.enums import LiquidityStatus, LiquidityType, SwingType
        from domain.liquidity import LiquidityLevel

        result = []
        for swing in state.swings:
            level_type = (
                LiquidityType.SWING_HIGH if swing.swing_type is SwingType.HIGH else LiquidityType.SWING_LOW
            )
            raw = f"{state.symbol}|{state.timeframe}|{level_type.value}|{swing.swing_id}"
            result.append(
                LiquidityLevel(
                    liquidity_id=sha256(raw.encode()).hexdigest()[:24],
                    symbol=state.symbol,
                    timeframe=state.timeframe,
                    liquidity_type=level_type,
                    price=swing.price,
                    created_at=swing.timestamp,
                    confirmed_at=swing.confirmed_at,
                    source_swing_ids=(swing.swing_id,),
                    strength=swing.strength,
                    status=LiquidityStatus.ACTIVE,
                )
            )
        return result

    def _score(self, level, state):
        freshness = self.freshness.factor(
            level.knowable_at, state.as_of, self.config.freshness_half_life_hours
        )
        normalized_strength = min(max(level.strength, 0.0) / self.config.strength_cap, 1.0)
        normalized_cluster = min(
            max(level.cluster_strength, 0.0) / self.config.cluster_strength_cap, 1.0
        )
        score = (
            self.config.strength_weight * normalized_strength
            + self.config.freshness_weight * freshness
            + self.config.cluster_weight * normalized_cluster
        )
        return replace(level, freshness_factor=freshness, liquidity_score=round(score, 8))
