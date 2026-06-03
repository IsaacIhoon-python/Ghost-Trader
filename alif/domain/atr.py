from dataclasses import dataclass

from domain.enums import VolatilityState


@dataclass(slots=True)
class ATRResult:
    value: float

    volatility_state: VolatilityState