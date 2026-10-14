from dataclasses import dataclass
from datetime import datetime

from domain.enums import TradeDirection


@dataclass(frozen=True, slots=True)
class ConfluenceZone:
    """An overlapping FVG and order-block zone for later research only."""

    zone_id: str
    direction: TradeDirection
    lower: float
    upper: float
    first_confirmed_at: datetime
    order_block_id: str
    fvg_source_index: int

    @property
    def midpoint(self) -> float:
        return (self.lower + self.upper) / 2
