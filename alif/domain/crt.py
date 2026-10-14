from dataclasses import dataclass
from datetime import datetime

from domain.enums import CRTSetupStatus, StructureType, TradeDirection


@dataclass(frozen=True, slots=True)
class PriceRange:
    started_at: datetime
    ended_at: datetime
    high: float
    low: float


@dataclass(frozen=True, slots=True)
class CRTSetup:
    """A research setup, not an instruction to submit an order."""

    setup_id: str
    symbol: str
    timeframe: str
    direction: TradeDirection
    status: CRTSetupStatus
    daily_range: PriceRange
    london_range: PriceRange
    sweep_at: datetime
    sweep_price: float
    structure_at: datetime
    structure_type: StructureType
    fvg_lower: float
    fvg_upper: float
    entry_price: float
    stop_loss: float
    target_price: float
    detected_at: datetime
    expires_at: datetime
    invalidated_at: datetime | None = None

    @property
    def risk(self) -> float:
        return abs(self.entry_price - self.stop_loss)

    @property
    def reward(self) -> float:
        return abs(self.target_price - self.entry_price)
