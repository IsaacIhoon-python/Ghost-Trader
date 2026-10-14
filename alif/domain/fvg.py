from dataclasses import dataclass
from datetime import datetime

from domain.enums import TradeDirection


@dataclass(frozen=True, slots=True)
class FairValueGap:
    direction: TradeDirection
    lower: float
    upper: float
    formed_at: datetime
    source_index: int
