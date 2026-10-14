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
