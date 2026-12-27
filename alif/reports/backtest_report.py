from dataclasses import dataclass

from research.statistics import (
    BacktestMetrics,
    bonferroni_alpha,
    bootstrap_expectancy_interval,
    expectancy_z_test,
    metrics,
    monte_carlo_terminal_equity,
)
from research.walk_forward import chronological_split, rolling_walk_forward
from research.validation import ValidationConfig, chronological_time_holdout


class BacktestReport:
    def render(self, trades, initial_balance: float, bootstrap_samples: int, monte_carlo_runs: int, hypotheses: int, candles=None, validation: ValidationConfig | None = None) -> str:
        summary = metrics(trades, initial_balance)
        lines = ["COST-AWARE PAPER BACKTEST", "=" * 86]
        lines.append(
            f"closed={summary.closed_trades} wins={summary.wins} losses={summary.losses} "
            f"ambiguous={summary.ambiguous} net={summary.net_pnl:.2f} max_dd={summary.max_drawdown:.2f}"
        )
        lines.append(
            f"expectancy={_format(summary.expectancy)} profit_factor={_format(summary.profit_factor)} "
            f"payoff={_format(summary.payoff_ratio)} final_equity={summary.final_equity:.2f}"
        )
        interval = bootstrap_expectancy_interval(trades, bootstrap_samples)
        if interval is not None:
            lines.append(f"bootstrap 95% expectancy interval=[{interval[0]:.2f}, {interval[1]:.2f}]")
        monte_carlo = monte_carlo_terminal_equity(trades, initial_balance, monte_carlo_runs)
        if monte_carlo is not None:
            lines.append(f"monte-carlo 5-95% terminal equity=[{monte_carlo[0]:.2f}, {monte_carlo[1]:.2f}]")
        walk_forward = chronological_split(trades, initial_balance)
        if walk_forward is not None:
            lines.append(
                f"walk-forward train={walk_forward.train.closed_trades} OOS={walk_forward.out_of_sample.closed_trades} "
                f"OOS expectancy={_format(walk_forward.out_of_sample.expectancy)}"
            )
        if candles is not None and validation is not None:
            holdout = chronological_time_holdout(tuple(candles), trades, initial_balance, validation)
            if holdout is not None:
                verdict = "PASS" if holdout.passed else "NOT VALIDATED"
                lines.append(
                    f"forward OOS ({validation.experiment_id}) start={holdout.cutoff.isoformat()} "
                    f"train={holdout.train.closed_trades} OOS={holdout.out_of_sample.closed_trades} "
                    f"crossing_discarded={holdout.discarded_crossing_trades} "
                    f"OOS expectancy={_format(holdout.out_of_sample.expectancy)} verdict={verdict}"
                )
                if not holdout.passed:
                    lines.append(
                        f"validation gate: requires >= {validation.min_oos_closed_trades} OOS closed trades and expectancy >= {validation.min_oos_expectancy:.2f}."
                    )
        rolling = rolling_walk_forward(trades, initial_balance)
        if rolling:
            window_desc = ", ".join(
                f"w{idx}:OOS={w.out_of_sample.closed_trades}/exp={_format(w.out_of_sample.expectancy)}"
                for idx, w in enumerate(rolling, start=1)
            )
            lines.append(f"rolling walk-forward: {window_desc}")
        alpha = bonferroni_alpha(hypotheses)
        z_test = expectancy_z_test(trades)
        if z_test is not None:
            z_stat, p_value = z_test
            sig = "SIGNIFICANT" if p_value < alpha else "NOT SIGNIFICANT"
            lines.append(
                f"expectancy z-test: z={z_stat:.2f} p={p_value:.5f} vs Bonferroni alpha={alpha:.5f} "
                f"(hypotheses={hypotheses}) => {sig}"
            )
        else:
            lines.append(
                f"multiple-testing threshold (Bonferroni, hypotheses={hypotheses})={alpha:.5f} (insufficient variance/sample for z-test)"
            )
        lines.append("Exploratory research only: verify costs, sample size, and locked forward-OOS results before any promotion.")
        lines.append("No execution approval: the forward OOS lock must pass before any execution discussion.")
        return "\n".join(lines)


def _format(value):
    return "n/a" if value is None else f"{value:.2f}"
