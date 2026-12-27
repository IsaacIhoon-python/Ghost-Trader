"""Domain models for read-only liquidity research."""

from dataclasses import dataclass
from datetime import datetime

from domain.enums import LiquidityStatus, LiquidityType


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
    confirmed_at: datetime | None = None
    status: LiquidityStatus = LiquidityStatus.ACTIVE

    @property
    def knowable_at(self) -> datetime:
        """Earliest timestamp at which the level is causally observable."""
        return self.confirmed_at if self.confirmed_at is not None else self.created_at

    @property
    def side(self) -> str:
        return "HIGH" if self.liquidity_type.value.endswith("HIGH") else "LOW"
