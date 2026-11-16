from domain.post_mortem import PostMortemStudy


class OOSPostMortemReport:
    """Human-readable evidence only; this report cannot propose a trade rule."""

    def render(self, study: PostMortemStudy) -> str:
        lines = ["FORWARD-OOS POST-MORTEM", "=" * 86]
        lines.append(
            f"experiment={study.experiment_id} locked_config={study.config_hash[:12]} "
            f"window={study.oos_start_at.isoformat()} to {study.as_of.isoformat()}"
        )
        lines.append(
            f"closed={study.closed_trades} net={study.net_pnl:.2f} expectancy={_format(study.expectancy)} "
            f"completed_candles={study.input_candle_count}"
        )
        lines.append("dimension       bucket             closed  wins/losses  net       expectancy  avg-hold-min")
        for bucket in study.buckets:
            lines.append(
                f"{bucket.dimension:<15} {bucket.label:<18} {bucket.closed_trades:>6} "
                f"{bucket.wins:>2}/{bucket.losses:<7} {bucket.net_pnl:>8.2f} "
                f"{bucket.expectancy:>11.2f} {bucket.average_hold_minutes:>13.1f}"
            )
        lines.append(
            "Descriptive post-mortem only: it does not change the failed experiment, create a signal, or authorize execution."
        )
        lines.append(
            "Any candidate rule must be separately documented and locked before it is evaluated on future unseen data."
        )
        return "\n".join(lines)


def _format(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"
