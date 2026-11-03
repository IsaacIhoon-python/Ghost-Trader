from domain.execution import ExecutionBlocked, ExecutionPermit, MarketOrderIntent
from domain.execution_safety import AccountRiskSnapshot, ExecutionRiskPolicy
from engines.execution_risk_engine import ExecutionRiskEngine
from infrastructure.mt5.order_router import MT5OrderRouter, OrderPreflight
from repositories.execution_safety_repository import ExecutionSafetyRepository


class ExecutionCoordinator:
    """Dormant coordinator: enforces kill switch, risk, deduplication, and audit."""

    def __init__(self, router: MT5OrderRouter, safety: ExecutionSafetyRepository) -> None:
        self.router = router
        self.safety = safety
        self.risk = ExecutionRiskEngine()

    def preflight(self, permit: ExecutionPermit, intent: MarketOrderIntent, policy: ExecutionRiskPolicy,
                  account: AccountRiskSnapshot, loss_per_lot: float, volume_min: float,
                  volume_max: float, volume_step: float) -> OrderPreflight:
        self._require_unhalted(intent.setup_id)
        decision = self.risk.evaluate(policy, account, loss_per_lot, volume_min, volume_max, volume_step)
        if not decision.allowed or decision.volume is None:
            self.safety.audit(intent.setup_id, "BLOCKED_RISK", decision.reason)
            raise ExecutionBlocked(decision.reason)
        sized = MarketOrderIntent(intent.setup_id, intent.symbol, intent.direction, decision.volume,
                                  intent.stop_loss, intent.take_profit, intent.max_deviation_points)
        preflight = self.router.preflight(permit, sized)
        self.safety.audit(intent.setup_id, "PREFLIGHT_OK", f"volume={decision.volume}; max_loss={decision.maximum_loss}")
        return preflight

    def submit(self, permit: ExecutionPermit, intent: MarketOrderIntent, preflight: OrderPreflight, *, confirmed_now: bool):
        self._require_unhalted(intent.setup_id)
        if not self.safety.claim_setup(intent.setup_id):
            self.safety.audit(intent.setup_id, "BLOCKED_DUPLICATE", "This setup was already reserved or submitted.")
            raise ExecutionBlocked("Duplicate setup submission was blocked.")
        try:
            result = self.router.submit(permit, preflight, confirmed_now=confirmed_now)
        except Exception as error:
            self.safety.mark_setup(intent.setup_id, "REJECTED")
            self.safety.audit(intent.setup_id, "SEND_REJECTED", str(error))
            raise
        ticket = int(result.order)
        self.safety.mark_setup(intent.setup_id, "SUBMITTED", ticket)
        self.safety.audit(intent.setup_id, "SUBMITTED", "Broker accepted the order request.", ticket)
        return result

    def _require_unhalted(self, setup_id: str) -> None:
        if self.safety.kill_switch_active():
            self.safety.audit(setup_id, "BLOCKED_KILL_SWITCH", "Global kill switch is active.")
            raise ExecutionBlocked("Global execution kill switch is active.")
