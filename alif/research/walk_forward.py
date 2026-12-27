from dataclasses import dataclass

from domain.trade import SimulatedTrade
from research.statistics import BacktestMetrics, metrics


@dataclass(frozen=True, slots=True)
class WalkForwardResult:
    train: BacktestMetrics
    out_of_sample: BacktestMetrics
    split_index: int


def chronological_split(
    trades: list[SimulatedTrade], initial_balance: float, train_fraction: float = 0.70
) -> WalkForwardResult | None:
    closed = sorted(
        (trade for trade in trades if trade.exit_price is not None and not trade.ambiguous),
        key=lambda trade: trade.entered_at,
    )
    if len(closed) < 4:
        return None
    split = int(len(closed) * train_fraction)
    if split == 0 or split == len(closed):
        return None
    return WalkForwardResult(metrics(closed[:split], initial_balance), metrics(closed[split:], initial_balance), split)


def rolling_walk_forward(
    trades: list[SimulatedTrade],
    initial_balance: float,
    windows: int = 3,
    train_fraction: float = 0.70,
) -> list[WalkForwardResult]:
    """Evaluate non-overlapping chronological OOS windows."""
    if windows < 1 or not 0.1 < train_fraction < 0.95:
        raise ValueError("Rolling walk-forward requires windows >= 1 and 0.1 < train_fraction < 0.95.")
    closed = sorted(
        (trade for trade in trades if trade.exit_price is not None and not trade.ambiguous),
        key=lambda trade: trade.entered_at,
    )
    window_size = len(closed) // (windows + 1)
    if window_size < 2:
        return []
    results: list[WalkForwardResult] = []
    for index in range(windows):
        train_end = window_size * (index + 1)
        oos_end = train_end + window_size if index < windows - 1 else len(closed)
        train_slice = closed[:train_end]
        oos_slice = closed[train_end:oos_end]
        if not train_slice or not oos_slice:
            continue
        results.append(
            WalkForwardResult(
                metrics(train_slice, initial_balance),
                metrics(oos_slice, initial_balance),
                train_end,
            )
        )
    return results
