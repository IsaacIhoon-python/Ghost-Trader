from domain.pre_registration import PreRegistration


class PreRegistrationReport:
    def render(self, registration: PreRegistration) -> str:
        return "\n".join((
            "PRE-REGISTERED RESEARCH HYPOTHESIS",
            "=" * 86,
            f"hypothesis={registration.hypothesis_id}",
            f"parent={registration.parent_experiment_id} source_post_mortem={registration.source_study_id}",
            f"evaluation starts={registration.evaluation_start_at.isoformat()} (completed M5 candles only)",
            "only rule change: allowed_liquidity_types=[SWING_HIGH]",
            f"gate: >= {registration.min_oos_closed_trades} closed OOS trades and expectancy >= {registration.min_oos_expectancy:.2f}",
            "Execution remains disabled. This registration is a research protocol, not a live-trading approval.",
        ))
