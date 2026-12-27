import math

from domain.execution_safety import AccountRiskSnapshot, ExecutionRiskPolicy, RiskDecision


class ExecutionRiskEngine:
    """Broker-value based size and exposure checks for a future executor."""

    def evaluate(
        self,
        policy: ExecutionRiskPolicy,
        snapshot: AccountRiskSnapshot,
        loss_per_lot: float,
        volume_min: float,
        volume_max: float,
        volume_step: float,
    ) -> RiskDecision:
        if snapshot.equity <= 0 or snapshot.daily_start_equity <= 0:
            return RiskDecision(False, None, None, "Account equity must be positive.")
        if loss_per_lot <= 0:
            return RiskDecision(False, None, None, "Broker-calculated loss per lot must be positive.")
        if not 0 < volume_min <= volume_max or volume_step <= 0:
            return RiskDecision(False, None, None, "Broker volume contract is invalid.")
        daily_loss = max(0.0, -snapshot.realized_pnl_today)
        if daily_loss >= snapshot.daily_start_equity * policy.daily_loss_limit:
            return RiskDecision(False, None, None, "Daily loss limit has already been reached.")
        if snapshot.open_positions >= policy.max_open_positions:
            return RiskDecision(False, None, None, "Maximum open-position limit has been reached.")
        if policy.max_spread_points is not None and (snapshot.spread_points is None or snapshot.spread_points > policy.max_spread_points):
            return RiskDecision(False, None, None, "Current spread exceeds the configured limit.")
        risk_cash = snapshot.equity * policy.risk_per_trade
        capped_volume = min(volume_max, risk_cash / loss_per_lot)
        steps = math.floor((capped_volume - volume_min) / volume_step + 1e-12)
        volume = volume_min + max(0, steps) * volume_step
        volume = round(volume, 10)
        maximum_loss = volume * loss_per_lot
        if capped_volume < volume_min or maximum_loss > risk_cash + 1e-9:
            return RiskDecision(False, None, None, "Minimum broker volume would exceed the per-trade risk limit.")
        if snapshot.open_risk_cash + maximum_loss > snapshot.equity * policy.max_open_risk + 1e-9:
            return RiskDecision(False, None, None, "Open risk plus new trade would exceed the maximum open risk limit.")
        return RiskDecision(True, volume, maximum_loss, "Risk, daily-loss, open-risk, exposure, and spread checks passed.")
