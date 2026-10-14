from dataclasses import dataclass

from domain.research_snapshot import ResearchSnapshot


@dataclass(frozen=True, slots=True)
class SnapshotComparison:
    previous: ResearchSnapshot
    current: ResearchSnapshot
    input_candle_delta: int
    data_gap_delta: int
    liquidity_level_delta: int
    event_delta: int
    oos_closed_trade_delta: int | None
    oos_expectancy_delta: float | None
