from dataclasses import dataclass
from math import erfc, sqrt
from random import Random

from domain.trade import SimulatedTrade


@dataclass(frozen=True, slots=True)
class BacktestMetrics:
    closed_trades: int
    wins: int
    losses: int
    ambiguous: int
    net_pnl: float
    gross_profit: float
    gross_loss: float
    expectancy: float | None
    profit_factor: float | None
    payoff_ratio: float | None
    max_drawdown: float
    final_equity: float


def metrics(trades: list[SimulatedTrade], initial_balance: float) -> BacktestMetrics:
    closed = [trade for trade in trades if trade.exit_price is not None and not trade.ambiguous]
    wins = [trade for trade in closed if trade.net_pnl > 0]
    losses = [trade for trade in closed if trade.net_pnl < 0]
    gross_profit = sum(trade.net_pnl for trade in wins)
    gross_loss = sum(trade.net_pnl for trade in losses)
    equity, peak, max_drawdown = initial_balance, initial_balance, 0.0
    for trade in closed:
        equity += trade.net_pnl
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, peak - equity)
    expectancy = None if not closed else sum(trade.net_pnl for trade in closed) / len(closed)
    profit_factor = None if gross_loss == 0 else gross_profit / abs(gross_loss)
    payoff = None if not losses else (gross_profit / len(wins) if wins else 0.0) / abs(gross_loss / len(losses))
    return BacktestMetrics(
        closed_trades=len(closed), wins=len(wins), losses=len(losses),
        ambiguous=sum(trade.ambiguous for trade in trades), net_pnl=sum(trade.net_pnl for trade in closed),
        gross_profit=gross_profit, gross_loss=gross_loss, expectancy=expectancy,
        profit_factor=profit_factor, payoff_ratio=payoff, max_drawdown=max_drawdown,
        final_equity=equity,
    )


def bootstrap_expectancy_interval(
    trades: list[SimulatedTrade], samples: int = 500, seed: int = 7
) -> tuple[float, float] | None:
    pnl = [trade.net_pnl for trade in trades if trade.exit_price is not None and not trade.ambiguous]
    if len(pnl) < 2:
        return None
    random = Random(seed)
    means = sorted(sum(random.choice(pnl) for _ in pnl) / len(pnl) for _ in range(samples))
    return means[int(samples * 0.025)], means[max(0, int(samples * 0.975) - 1)]


def monte_carlo_terminal_equity(
    trades: list[SimulatedTrade], initial_balance: float, runs: int = 500, seed: int = 17
) -> tuple[float, float] | None:
    pnl = [trade.net_pnl for trade in trades if trade.exit_price is not None and not trade.ambiguous]
    if not pnl:
        return None
    random = Random(seed)
    terminal = sorted(initial_balance + sum(random.choice(pnl) for _ in pnl) for _ in range(runs))
    return terminal[int(runs * 0.05)], terminal[max(0, int(runs * 0.95) - 1)]


def bonferroni_alpha(hypotheses: int, base_alpha: float = 0.05) -> float:
    if hypotheses < 1:
        raise ValueError("Hypothesis count must be at least 1.")
    if not 0.0 < base_alpha < 1.0:
        raise ValueError("Base alpha must be strictly between 0 and 1.")
    return base_alpha / hypotheses


def expectancy_z_test(trades: list[SimulatedTrade]) -> tuple[float, float] | None:
    """Two-sided large-sample z-test of H0: mean trade net PnL == 0."""
    pnl = [trade.net_pnl for trade in trades if trade.exit_price is not None and not trade.ambiguous]
    n = len(pnl)
    if n < 2:
        return None
    mean = sum(pnl) / n
    variance = sum((value - mean) ** 2 for value in pnl) / (n - 1)
    if variance <= 0:
        return None
    z_stat = mean / sqrt(variance / n)
    p_value = erfc(abs(z_stat) / sqrt(2.0))
    return z_stat, p_value
