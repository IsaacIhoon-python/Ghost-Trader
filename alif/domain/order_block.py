from dataclasses import dataclass
from datetime import datetime

from domain.enums import OrderBlockStatus, TradeDirection


@dataclass(frozen=True, slots=True)
class OrderBlock:
    """A causally confirmed price zone for separate research experiments.

    This is descriptive market data.  It is intentionally not an order or a
    trade instruction.
    """

    order_block_id: str
    direction: TradeDirection
    lower: float
    upper: float
    formed_at: datetime
    confirmed_at: datetime
    source_index: int
    confirmation_index: int

    @property
    def midpoint(self) -> float:
        return (self.lower + self.upper) / 2


@dataclass(frozen=True, slots=True)
class OrderBlockLifecycle:
    """The state of an order block as of a completed-candle snapshot."""

    order_block: OrderBlock
    status: OrderBlockStatus
    status_at: datetime | None
