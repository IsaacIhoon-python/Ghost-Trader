from domain.pre_registration import PreRegistration
from research.validation import TimeHoldoutResult


class CandidateValidationReport:
    def render(self, registration: PreRegistration, result: TimeHoldoutResult | None) -> str:
        lines = ["PRE-REGISTERED CANDIDATE VALIDATION", "=" * 86]
        lines.append(
            f"hypothesis={registration.hypothesis_id} start={registration.evaluation_start_at.isoformat()} "
            "source=completed M5 candles only"
        )
        if result is None:
            return "\n".join(lines + ["Not enough completed candles to evaluate the fixed start."])
        oos = result.out_of_sample
        verdict = "PASS" if result.passed else "NOT VALIDATED"
        lines.append(
            f"closed={oos.closed_trades} wins={oos.wins} losses={oos.losses} net={oos.net_pnl:.2f} "
            f"expectancy={_format(oos.expectancy)} crossing_discarded={result.discarded_crossing_trades} verdict={verdict}"
        )
        lines.append(
            f"gate: >= {registration.min_oos_closed_trades} closed OOS trades and expectancy >= {registration.min_oos_expectancy:.2f}."
        )
        lines.append("Research only: no signal, chart action, or order submission is enabled.")
        return "\n".join(lines)


def _format(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"
