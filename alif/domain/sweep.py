from dataclasses import dataclass
from datetime import datetime

from domain.enums import TradeDirection


@dataclass(frozen=True, slots=True)
class LiquiditySweep:
    direction: TradeDirection
    swept_at: datetime
    price: float
    source_index: int
