from dataclasses import dataclass
from datetime import datetime

from domain.enums import TradeDirection


class ExecutionBlocked(RuntimeError):
    """Raised before a routing request can reach an MT5 trade function."""


@dataclass(frozen=True, slots=True)
class ExecutionPermit:
    """Short-lived evidence that every non-broker execution guard has passed."""

    allowed: bool
    profile_id: str | None
    experiment_id: str
    snapshot_id: str | None
    issued_at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class MarketOrderIntent:
    """A fully specified market-order intent; it does not submit an order."""

    setup_id: str
    symbol: str
    direction: TradeDirection
    volume: float
    stop_loss: float
    take_profit: float
    max_deviation_points: int = 10

    def __post_init__(self) -> None:
        if not self.setup_id or not self.symbol:
            raise ValueError("An execution intent requires a setup id and symbol.")
        if self.volume <= 0:
            raise ValueError("Order volume must be positive.")
        if self.stop_loss <= 0 or self.take_profit <= 0:
            raise ValueError("Stop loss and take profit must be positive prices.")
        if self.max_deviation_points < 0:
            raise ValueError("Maximum deviation cannot be negative.")
