"""Chronological, time-based holdout checks for paper-research results."""

from dataclasses import dataclass
from datetime import datetime, timezone

from domain.candle import Candle
from domain.trade import SimulatedTrade
from research.statistics import BacktestMetrics, metrics


@dataclass(frozen=True, slots=True)
class ValidationConfig:
    oos_fraction: float = 0.30
    min_oos_closed_trades: int = 30
    min_oos_expectancy: float = 0.0
    experiment_id: str = "xauusd-m5-liquidity-v1"
    oos_start_at: datetime | None = None

    def __post_init__(self) -> None:
        if not 0.0 < self.oos_fraction < 1.0:
            raise ValueError("Out-of-sample fraction must be strictly between zero and one.")
        if self.min_oos_closed_trades < 1:
            raise ValueError("Minimum OOS trade count must be positive.")


@dataclass(frozen=True, slots=True)
class TimeHoldoutResult:
    cutoff: datetime
    train: BacktestMetrics
    out_of_sample: BacktestMetrics
    discarded_crossing_trades: int
    passed: bool


def chronological_time_holdout(
    candles: tuple[Candle, ...],
    trades: list[SimulatedTrade],
    initial_balance: float,
    config: ValidationConfig,
) -> TimeHoldoutResult | None:
    """Split by time, never by trade count, and discard trades straddling the cutoff."""
    if len(candles) < 2:
        return None
    if config.oos_start_at is not None:
        cutoff = config.oos_start_at.astimezone(timezone.utc)
    else:
        cutoff_index = int(len(candles) * (1.0 - config.oos_fraction))
        cutoff_index = min(max(cutoff_index, 1), len(candles) - 1)
        cutoff = candles[cutoff_index].timestamp
    train: list[SimulatedTrade] = []
    out_of_sample: list[SimulatedTrade] = []
    crossing = 0
    for trade in trades:
        if trade.exit_price is None or trade.ambiguous:
            continue
        if trade.entered_at < cutoff and trade.exited_at < cutoff:
            train.append(trade)
        elif trade.entered_at >= cutoff:
            out_of_sample.append(trade)
        else:
            crossing += 1
    train_metrics = metrics(train, initial_balance)
    oos_metrics = metrics(out_of_sample, initial_balance)
    passed = (
        oos_metrics.closed_trades >= config.min_oos_closed_trades
        and oos_metrics.expectancy is not None
        and oos_metrics.expectancy >= config.min_oos_expectancy
    )
    return TimeHoldoutResult(cutoff, train_metrics, oos_metrics, crossing, passed)
