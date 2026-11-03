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
