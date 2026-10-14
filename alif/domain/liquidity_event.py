from dataclasses import dataclass
from datetime import datetime

from domain.enums import EventOutcomeStatus, PathType, StructureType, TradeDirection


@dataclass(frozen=True, slots=True)
class LiquidityEvent:
    """Observed historical behavior around a liquidity level; never a P&L claim."""

    event_id: str
    liquidity_id: str
    symbol: str
    timeframe: str
    direction: TradeDirection
    touched_at: datetime
    taken_at: datetime
    swept_at: datetime
    first_known_at: datetime
    entry_price: float
    stop_price: float
    target_price: float
    structure_at: datetime | None
    structure_type: StructureType | None
    outcome_status: EventOutcomeStatus
    observed_until: datetime
    mfe: float
    mae: float
    time_to_target_seconds: float | None
    time_to_invalidation_seconds: float | None
    path_type: PathType | None
