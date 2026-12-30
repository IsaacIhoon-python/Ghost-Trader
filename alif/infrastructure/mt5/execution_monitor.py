"""Read-only MT5 inputs for a future execution coordinator.

This module is not used by the research validator and never sends an order.
"""

from datetime import datetime, time, timezone

from domain.enums import TradeDirection
from domain.execution import ExecutionBlocked, MarketOrderIntent
from domain.execution_safety import AccountRiskSnapshot, BrokerReconciliation


class MT5ExecutionMonitor:
    def __init__(self, mt5_module) -> None:
        self.mt5 = mt5_module

    def loss_per_lot(self, intent: MarketOrderIntent, entry_price: float) -> float:
        order_type = self.mt5.ORDER_TYPE_BUY if intent.direction is TradeDirection.LONG else self.mt5.ORDER_TYPE_SELL
        profit = self.mt5.order_calc_profit(order_type, intent.symbol, 1.0, entry_price, intent.stop_loss)
        if profit is None:
            raise ExecutionBlocked(f"MT5 order_calc_profit failed: {self.mt5.last_error()}")
        return abs(float(profit))

    def risk_snapshot(
        self, symbol: str, now: datetime | None = None, safety_repository=None
    ) -> AccountRiskSnapshot:
        observed_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        account = self.mt5.account_info()
        tick = self.mt5.symbol_info_tick(symbol)
        info = self.mt5.symbol_info(symbol)
        if account is None or tick is None or info is None:
            raise ExecutionBlocked(f"MT5 could not retrieve account or quote state: {self.mt5.last_error()}")
        start = datetime.combine(observed_at.date(), time.min, tzinfo=timezone.utc)
        deals = self.mt5.history_deals_get(start, observed_at) or ()
        realized = sum(float(deal.profit) + float(deal.commission) + float(deal.swap) for deal in deals)
        positions = self.mt5.positions_get(symbol=symbol) or ()
        spread_points = (float(tick.ask) - float(tick.bid)) / float(info.point)
        if safety_repository is not None:
            daily_start_equity = safety_repository.get_or_record_daily_start_equity(
                observed_at.date(), float(account.equity), observed_at
            )
        else:
            daily_start_equity = float(account.equity) - realized
        return AccountRiskSnapshot(float(account.equity), daily_start_equity, realized, len(positions), spread_points)

    def reconcile_setup(self, setup_id: str, symbol: str) -> BrokerReconciliation:
        """Read broker positions and pending orders; this never changes broker state."""
        tag = f"ALIF:{setup_id}"
        positions = self.mt5.positions_get(symbol=symbol) or ()
        orders = self.mt5.orders_get(symbol=symbol) or ()
        position_tickets = tuple(int(position.ticket) for position in positions if getattr(position, "comment", "") == tag)
        order_tickets = tuple(int(order.ticket) for order in orders if getattr(order, "comment", "") == tag)
        return BrokerReconciliation(setup_id, position_tickets, order_tickets)

    def reconcile_pending(self, symbol: str, safety_repository) -> list[BrokerReconciliation]:
        """Read-only restart recovery: compare every RESERVED/SUBMITTED intent against MT5."""
        return [
            self.reconcile_setup(intent["setup_id"], symbol)
            for intent in safety_repository.pending_intents()
        ]
