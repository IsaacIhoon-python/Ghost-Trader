from domain.enums import LiquidityType, SwingType
from domain.market_state import MarketState
from engines.equal_high_engine import _EqualLevelDetector


class EqualLowEngine:
    def detect(self, state: MarketState, tolerance_atr: float = 0.15):
        return _EqualLevelDetector(SwingType.LOW, LiquidityType.EQUAL_LOW).detect(
            state, tolerance_atr
        )
