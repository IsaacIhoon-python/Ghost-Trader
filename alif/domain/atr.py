from dataclasses import dataclass
from datetime import datetime

from domain.enums import VolatilityState


@dataclass(slots=True)
class ATRResult:
    value: float

    volatility_state: VolatilityState

    period: int = 14

    as_of: datetime | None = None
