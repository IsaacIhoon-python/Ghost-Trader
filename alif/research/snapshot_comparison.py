from domain.research_snapshot import ResearchSnapshot
from domain.snapshot_comparison import SnapshotComparison


def compare_snapshots(previous: ResearchSnapshot, current: ResearchSnapshot) -> SnapshotComparison:
    if (previous.symbol, previous.timeframe) != (current.symbol, current.timeframe):
        raise ValueError("Snapshots can only be compared for the same symbol and timeframe.")
    if previous.as_of >= current.as_of:
        raise ValueError("Snapshot comparison requires a strictly newer current snapshot.")
    oos_trade_delta = None
    if previous.oos_closed_trades is not None and current.oos_closed_trades is not None:
        oos_trade_delta = current.oos_closed_trades - previous.oos_closed_trades
    oos_expectancy_delta = None
    if previous.oos_expectancy is not None and current.oos_expectancy is not None:
        oos_expectancy_delta = current.oos_expectancy - previous.oos_expectancy
    return SnapshotComparison(
        previous, current,
        current.input_candle_count - previous.input_candle_count,
        current.data_gap_count - previous.data_gap_count,
        current.liquidity_level_count - previous.liquidity_level_count,
        current.event_count - previous.event_count,
        oos_trade_delta,
        oos_expectancy_delta,
    )
