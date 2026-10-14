from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ResearchSnapshot:
    snapshot_id: str
    symbol: str
    timeframe: str
    as_of: datetime
    input_started_at: datetime
    input_candle_count: int
    data_fresh: bool
    data_gap_count: int
    liquidity_level_count: int
    crt_setup_count: int
    event_count: int
    oos_closed_trades: int | None
    oos_expectancy: float | None
    validation_passed: bool | None
    captured_at: datetime
