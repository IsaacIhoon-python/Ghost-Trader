"""Domain models for read-only liquidity research."""

from dataclasses import dataclass
from datetime import datetime

from domain.enums import LiquidityType


@dataclass(frozen=True, slots=True)
class LiquidityLevel:
    liquidity_id: str
    symbol: str
    timeframe: str
    liquidity_type: LiquidityType
    price: float
    created_at: datetime
    source_swing_ids: tuple[str, ...]
    strength: float
    freshness_factor: float = 0.0
    cluster_strength: float = 0.0
    liquidity_score: float = 0.0
    cluster_id: str | None = None
    is_active: bool = True

    @property
    def side(self) -> str:
        return "HIGH" if self.liquidity_type.value.endswith("HIGH") else "LOW"
