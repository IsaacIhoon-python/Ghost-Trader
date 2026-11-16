"""Forward-only evaluation for an already pre-registered candidate."""

from collections.abc import Sequence

from domain.candle import Candle
from domain.pre_registration import PreRegistration
from domain.trade import SimulatedTrade
from research.validation import TimeHoldoutResult, ValidationConfig, chronological_time_holdout


def evaluate_pre_registered_candidate(
    candles: Sequence[Candle],
    trades: Sequence[SimulatedTrade],
    registration: PreRegistration,
    initial_balance: float,
) -> TimeHoldoutResult | None:
    """Apply the registered start and gate, never a rolling or retrospective cutoff."""
    config = ValidationConfig(
        experiment_id=registration.hypothesis_id,
        min_oos_closed_trades=registration.min_oos_closed_trades,
        min_oos_expectancy=registration.min_oos_expectancy,
        oos_start_at=registration.evaluation_start_at,
    )
    return chronological_time_holdout(tuple(candles), list(trades), initial_balance, config)
