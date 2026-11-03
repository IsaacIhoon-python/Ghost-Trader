"""Dormant MT5 market-order adapter.

Nothing imports or invokes this adapter from ALIF's normal research command.  It
requires both an ExecutionPermit and an immediate caller-supplied confirmation
before it can call MetaTrader5.order_send.
"""

import math
from dataclasses import dataclass

from domain.enums import TradeDirection
from domain.execution import ExecutionBlocked, ExecutionPermit, MarketOrderIntent


@dataclass(frozen=True, slots=True)
class OrderPreflight:
    request: dict
    check_retcode: int
    check_comment: str


class MT5OrderRouter:
    """Preflight and submit market orders only after every explicit safety gate."""

    def __init__(self, mt5_module) -> None:
        self.mt5 = mt5_module

    def preflight(self, permit: ExecutionPermit, intent: MarketOrderIntent) -> OrderPreflight:
        self._require_permit(permit)
        info = self.mt5.symbol_info(intent.symbol)
        tick = self.mt5.symbol_info_tick(intent.symbol)
        if info is None or tick is None:
            raise ExecutionBlocked("MT5 could not obtain current symbol information and quote.")
        if not getattr(info, "visible", False):
            raise ExecutionBlocked("The requested symbol is not visible in MT5 Market Watch.")
        self._validate_volume(intent.volume, info)
        price = tick.ask if intent.direction is TradeDirection.LONG else tick.bid
        self._validate_protection(intent, price)
        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": intent.symbol,
            "volume": intent.volume,
            "type": self.mt5.ORDER_TYPE_BUY if intent.direction is TradeDirection.LONG else self.mt5.ORDER_TYPE_SELL,
            "price": price,
            "sl": intent.stop_loss,
            "tp": intent.take_profit,
            "deviation": intent.max_deviation_points,
            "magic": 2600001,
            "comment": f"ALIF:{intent.setup_id}",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self.mt5.ORDER_FILLING_RETURN,
        }
        result = self.mt5.order_check(request)
        if result is None:
            raise ExecutionBlocked(f"MT5 order_check failed: {self.mt5.last_error()}")
        retcode = int(result.retcode)
        if retcode != 0:
            raise ExecutionBlocked(f"MT5 order_check rejected the request ({retcode}): {result.comment}")
        return OrderPreflight(request, retcode, str(result.comment))

    def submit(self, permit: ExecutionPermit, preflight: OrderPreflight, *, confirmed_now: bool):
        """Submit only after a human confirms this exact, already-checked request."""
        self._require_permit(permit)
        if not confirmed_now:
            raise ExecutionBlocked("MT5 order_send requires an immediate confirmation for this exact request.")
        result = self.mt5.order_send(preflight.request)
        if result is None:
            raise ExecutionBlocked(f"MT5 order_send failed: {self.mt5.last_error()}")
        if int(result.retcode) != self.mt5.TRADE_RETCODE_DONE:
            raise ExecutionBlocked(f"MT5 order_send was not executed ({result.retcode}): {result.comment}")
        return result

    @staticmethod
    def _require_permit(permit: ExecutionPermit) -> None:
        if not permit.allowed:
            raise ExecutionBlocked(permit.reason)

    @staticmethod
    def _validate_volume(volume: float, info) -> None:
        if not info.volume_min <= volume <= info.volume_max:
            raise ExecutionBlocked("Requested volume is outside the broker contract limits.")
        steps = (volume - info.volume_min) / info.volume_step
        if not math.isclose(steps, round(steps), abs_tol=1e-9):
            raise ExecutionBlocked("Requested volume does not match the broker volume step.")

    @staticmethod
    def _validate_protection(intent: MarketOrderIntent, price: float) -> None:
        if intent.direction is TradeDirection.LONG and not intent.stop_loss < price < intent.take_profit:
            raise ExecutionBlocked("A long order requires stop < current price < target.")
        if intent.direction is TradeDirection.SHORT and not intent.take_profit < price < intent.stop_loss:
            raise ExecutionBlocked("A short order requires target < current price < stop.")
