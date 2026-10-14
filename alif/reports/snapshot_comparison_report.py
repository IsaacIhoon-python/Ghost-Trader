from domain.snapshot_comparison import SnapshotComparison


class SnapshotComparisonReport:
    def render(self, comparison: SnapshotComparison | None) -> str:
        lines = ["SNAPSHOT CHANGE", "=" * 86]
        if comparison is None:
            return "\n".join(lines + ["No earlier completed-candle snapshot is available for comparison."])
        previous, current = comparison.previous, comparison.current
        lines.append(f"from={previous.as_of.isoformat()} to={current.as_of.isoformat()}")
        if previous.input_started_at != current.input_started_at:
            lines.append(
                f"rolling_window_start={previous.input_started_at.isoformat()} -> {current.input_started_at.isoformat()}"
            )
        lines.append(
            f"data=fresh:{previous.data_fresh}->{current.data_fresh} gaps={_signed(comparison.data_gap_delta)} "
            f"input_candles={_signed(comparison.input_candle_delta)}"
        )
        lines.append(
            f"liquidity={_signed(comparison.liquidity_level_delta)} events={_signed(comparison.event_delta)}"
        )
        oos_trades = "n/a" if comparison.oos_closed_trade_delta is None else _signed(comparison.oos_closed_trade_delta)
        oos_expectancy = "n/a" if comparison.oos_expectancy_delta is None else f"{comparison.oos_expectancy_delta:+.2f}"
        lines.append(f"forward_oos_closed={oos_trades} expectancy_change={oos_expectancy}")
        lines.append("Count deltas reflect the rolling input window and are not trade signals.")
        return "\n".join(lines)


def _signed(value: int) -> str:
    return f"{value:+d}"
