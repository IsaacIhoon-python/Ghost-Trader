from hashlib import sha256

from domain.enums import LiquidityStatus, LiquidityType, SwingType
from domain.liquidity import LiquidityLevel
from domain.market_state import MarketState


class EqualHighEngine:
    def detect(self, state: MarketState, tolerance_atr: float = 0.15) -> list[LiquidityLevel]:
        return _EqualLevelDetector(SwingType.HIGH, LiquidityType.EQUAL_HIGH).detect(
            state, tolerance_atr
        )


class _EqualLevelDetector:
    def __init__(self, swing_type: SwingType, liquidity_type: LiquidityType) -> None:
        self.swing_type = swing_type
        self.liquidity_type = liquidity_type

    def detect(self, state: MarketState, tolerance_atr: float) -> list[LiquidityLevel]:
        if tolerance_atr <= 0:
            raise ValueError("Equal-level tolerance must be positive.")
        candidates = [s for s in state.swings if s.swing_type is self.swing_type]
        levels: list[LiquidityLevel] = []
        used_pairs: set[tuple[str, str]] = set()
        for index, first in enumerate(candidates):
            for second in candidates[index + 1 :]:
                pair = tuple(sorted((first.swing_id, second.swing_id)))
                if pair in used_pairs:
                    continue
                confirmed_at = max(first.confirmed_at, second.confirmed_at)
                causal_atr = state.causal_atr_at(confirmed_at)
                if causal_atr is None or causal_atr <= 0:
                    continue
                tolerance = causal_atr * tolerance_atr
                if abs(first.price - second.price) > tolerance:
                    continue
                used_pairs.add(pair)
                price = (first.price + second.price) / 2
                created_at = min(first.timestamp, second.timestamp)
                seed = f"{state.symbol}|{state.timeframe}|{self.liquidity_type.value}|{pair[0]}|{pair[1]}"
                liquidity_id = sha256(seed.encode()).hexdigest()[:24]
                levels.append(
                    LiquidityLevel(
                        liquidity_id=liquidity_id,
                        symbol=state.symbol,
                        timeframe=state.timeframe,
                        liquidity_type=self.liquidity_type,
                        price=price,
                        created_at=created_at,
                        confirmed_at=confirmed_at,
                        source_swing_ids=pair,
                        strength=(first.strength + second.strength) / 2,
                        status=LiquidityStatus.ACTIVE,
                    )
                )
        return levels
