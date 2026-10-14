from dataclasses import dataclass
from datetime import datetime

from domain.enums import FairValueGapStatus, TradeDirection


@dataclass(frozen=True, slots=True)
class FairValueGap:
    direction: TradeDirection
    lower: float
    upper: float
    formed_at: datetime
    source_index: int

    @property
    def width(self) -> float:
        return self.upper - self.lower


@dataclass(frozen=True, slots=True)
class FairValueGapLifecycle:
    fair_value_gap: FairValueGap
    status: FairValueGapStatus
    status_at: datetime | None


@dataclass(frozen=True, slots=True)
class FairValueGapQuality:
    fair_value_gap: FairValueGap
    width_atr: float
    score: float
