from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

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

    @property
    def fvg_id(self) -> str:
        raw = "|".join(
            (self.direction.value, self.formed_at.isoformat(), str(self.source_index), f"{self.lower:.10f}", f"{self.upper:.10f}")
        )
        return sha256(raw.encode("utf-8")).hexdigest()[:24]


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
