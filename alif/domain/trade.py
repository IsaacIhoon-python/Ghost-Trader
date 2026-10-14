from dataclasses import dataclass
from datetime import datetime

from domain.enums import TradeDirection


@dataclass(frozen=True, slots=True)
class ContractSpec:
    symbol: str
    point: float
    contract_size: float
    volume_min: float
    volume_max: float
    volume_step: float
    leverage: float

    def __post_init__(self) -> None:
        if self.point <= 0 or self.contract_size <= 0 or self.leverage <= 0:
            raise ValueError("Contract point, size, and leverage must be positive.")


@dataclass(frozen=True, slots=True)
class SimulatedTrade:
    event_id: str
    direction: TradeDirection
    entered_at: datetime
    exited_at: datetime | None
    entry_price: float
    exit_price: float | None
    stop_price: float
    target_price: float
    gross_pnl: float
    commission: float
    net_pnl: float
    margin_required: float
    outcome: str
    ambiguous: bool = False
