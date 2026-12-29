from datetime import datetime, timezone

import pytest

from domain.account_profile import AccountIdentity, AccountMode, AccountProfile
from domain.enums import TradeDirection
from domain.execution import ExecutionBlocked, ExecutionPermit, MarketOrderIntent
from domain.research_snapshot import ResearchSnapshot
from engines.execution_gate_engine import ExecutionGateEngine
from infrastructure.mt5.order_router import MT5OrderRouter


UTC = timezone.utc
STAMP = datetime(2026, 11, 3, tzinfo=UTC)


def profile(mode: AccountMode = AccountMode.EXECUTION) -> AccountProfile:
    return AccountProfile("demo", 42, "Deriv-Demo", "C:/MT5/terminal64.exe", ("XAUUSD",), mode, STAMP, datetime(2026, 12, 3, tzinfo=UTC), STAMP)


def snapshot(passed: bool) -> ResearchSnapshot:
    return ResearchSnapshot("snapshot", "XAUUSD", "M5", STAMP, STAMP, 10000, True, 0, 1, 0, 1, 30, 0.1, passed, STAMP)


def test_execution_gate_defaults_to_denial_even_for_a_passing_snapshot() -> None:
    permit = ExecutionGateEngine(False, "locked-v1").evaluate(
        profile(), AccountIdentity(42, "Deriv-Demo"), "XAUUSD", snapshot(True), STAMP
    )

    assert not permit.allowed
    assert "disabled" in permit.reason


def test_execution_gate_requires_a_passing_locked_snapshot() -> None:
    permit = ExecutionGateEngine(True, "locked-v1").evaluate(
        profile(), AccountIdentity(42, "Deriv-Demo"), "XAUUSD", snapshot(False), STAMP
    )

    assert not permit.allowed
    assert "has not passed" in permit.reason


class NoOrderMT5:
    def order_send(self, request):
        raise AssertionError("order_send must never be reached when the permit is blocked")


def test_router_cannot_call_mt5_when_execution_is_blocked() -> None:
    permit = ExecutionPermit(False, "demo", "locked-v1", None, STAMP, "Global execution is disabled by configuration.")
    intent = MarketOrderIntent("setup", "XAUUSD", TradeDirection.LONG, 0.01, 3900.0, 3920.0)

    with pytest.raises(ExecutionBlocked, match="disabled"):
        MT5OrderRouter(NoOrderMT5()).preflight(permit, intent)


class FakeBrokerMT5:
    TRADE_ACTION_DEAL = 1
    ORDER_TYPE_BUY = 0
    ORDER_TYPE_SELL = 1
    ORDER_TIME_GTC = 0
    ORDER_FILLING_FOK = 0
    ORDER_FILLING_IOC = 1
    ORDER_FILLING_RETURN = 2
    ACCOUNT_TRADE_MODE_DEMO = 0

    def __init__(self, trade_mode: int, filling_mode: int) -> None:
        self._trade_mode = trade_mode
        self._filling_mode = filling_mode

    def account_info(self):
        return type("Account", (), {"trade_mode": self._trade_mode})()

    def symbol_info(self, symbol):
        return type(
            "Info",
            (),
            {
                "visible": True,
                "volume_min": 0.01,
                "volume_max": 10.0,
                "volume_step": 0.01,
                "filling_mode": self._filling_mode,
                "point": 0.01,
                "trade_stops_level": 20,
            },
        )()

    def symbol_info_tick(self, symbol):
        return type("Tick", (), {"ask": 3910.0, "bid": 3909.5})()

    def order_check(self, request):
        return type("Check", (), {"retcode": 0, "comment": "ok"})()


def test_router_discovers_filling_mode_and_refuses_non_demo_accounts() -> None:
    permit = ExecutionPermit(True, "demo", "locked-v2", "snap", STAMP, "ok")
    intent = MarketOrderIntent("setup", "XAUUSD", TradeDirection.LONG, 0.01, 3900.0, 3920.0)

    preflight = MT5OrderRouter(FakeBrokerMT5(trade_mode=0, filling_mode=2)).preflight(permit, intent)
    assert preflight.request["type_filling"] == FakeBrokerMT5.ORDER_FILLING_IOC

    with pytest.raises(ExecutionBlocked, match="non-demo"):
        MT5OrderRouter(FakeBrokerMT5(trade_mode=2, filling_mode=2)).preflight(permit, intent)


def test_router_enforces_broker_stops_level_distance() -> None:
    permit = ExecutionPermit(True, "demo", "locked-v2", "snap", STAMP, "ok")
    too_close_sl = MarketOrderIntent("setup", "XAUUSD", TradeDirection.LONG, 0.01, 3909.90, 3920.0)
    too_close_tp = MarketOrderIntent("setup", "XAUUSD", TradeDirection.LONG, 0.01, 3900.0, 3910.10)

    with pytest.raises(ExecutionBlocked, match="Stop-loss distance"):
        MT5OrderRouter(FakeBrokerMT5(trade_mode=0, filling_mode=1)).preflight(permit, too_close_sl)
    with pytest.raises(ExecutionBlocked, match="Take-profit distance"):
        MT5OrderRouter(FakeBrokerMT5(trade_mode=0, filling_mode=1)).preflight(permit, too_close_tp)
