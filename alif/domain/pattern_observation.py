from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class PatternCell:
    """A descriptive aggregate of completed XAUUSD candles.

    The fields describe the candle at the time it closed.  They deliberately
    contain no future-return or trade-outcome information.
    """

    utc_session: str
    weekday: str
    volatility_state: str
    observations: int
    bullish_count: int
    bearish_count: int
    flat_count: int
    directional_balance: float
    mean_normalized_range: float
    mean_normalized_body: float


@dataclass(frozen=True, slots=True)
class PatternObservationSnapshot:
    snapshot_id: str
    symbol: str
    timeframe: str
    as_of: datetime
    input_started_at: datetime
    input_candle_count: int
    data_fresh: bool
    data_gap_count: int
    cells: tuple[PatternCell, ...]
    captured_at: datetime
