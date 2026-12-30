from datetime import datetime, timezone

import pytest

from domain.enums import TradeDirection
from domain.execution import ExecutionBlocked
from domain.execution_safety import AccountRiskSnapshot, ExecutionRiskPolicy
from domain.execution import ExecutionBlocked, ExecutionPermit
from domain.account_profile import AccountMode, AccountProfile
from engines.demo_execution_test_engine import DemoExecutionTestEngine
from engines.execution_risk_engine import ExecutionRiskEngine
from infrastructure.database.database import Database
from infrastructure.mt5.execution_monitor import MT5ExecutionMonitor
from repositories.execution_safety_repository import ExecutionSafetyRepository


UTC = timezone.utc
STAMP = datetime(2026, 11, 3, tzinfo=UTC)


def account(**overrides) -> AccountRiskSnapshot:
    values = dict(equity=1_000.0, daily_start_equity=1_000.0, realized_pnl_today=0.0, open_positions=0, spread_points=2.0)
    values.update(overrides)
    return AccountRiskSnapshot(**values)


def test_broker_loss_sizing_uses_risk_budget_and_contract_step() -> None:
    decision = ExecutionRiskEngine().evaluate(ExecutionRiskPolicy(), account(), 100.0, 0.01, 10.0, 0.01)

    assert decision.allowed
    assert decision.volume == 0.02
    assert decision.maximum_loss == 2.0

    one_percent = ExecutionRiskEngine().evaluate(
        ExecutionRiskPolicy(risk_per_trade=0.01, daily_loss_limit=0.05), account(), 100.0, 0.01, 10.0, 0.01
    )
    assert one_percent.allowed
    assert one_percent.volume == 0.1
    assert one_percent.maximum_loss == 10.0


def test_risk_engine_blocks_daily_loss_open_risk_and_position_limit() -> None:
    engine = ExecutionRiskEngine()
    daily = engine.evaluate(ExecutionRiskPolicy(), account(realized_pnl_today=-10.0), 100.0, 0.01, 10.0, 0.01)
    open_risk = engine.evaluate(ExecutionRiskPolicy(), account(open_risk_cash=9.0), 100.0, 0.01, 10.0, 0.01)
    positions = engine.evaluate(ExecutionRiskPolicy(), account(open_positions=1), 100.0, 0.01, 10.0, 0.01)

    assert not daily.allowed and "Daily loss" in daily.reason
    assert not open_risk.allowed and "open risk" in open_risk.reason
    assert not positions.allowed and "open-position" in positions.reason


def test_safety_repository_fails_closed_deduplicates_and_audits() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ExecutionSafetyRepository(database.connection)

    assert repository.kill_switch_active()
    repository.set_kill_switch(False, "demo readiness only", STAMP)
    assert not repository.kill_switch_active()
    assert repository.claim_setup("setup-1", STAMP)
    assert not repository.claim_setup("setup-1", STAMP)
    record = repository.audit("setup-1", "PREFLIGHT_OK", "test", now=STAMP)

    assert record.event_type == "PREFLIGHT_OK"
    assert database.connection.execute("SELECT COUNT(*) FROM execution_audit").fetchone()[0] == 1


class ReconcileMT5:
    def positions_get(self, symbol):
        return (type("Position", (), {"ticket": 1, "comment": "ALIF:setup-1"})(),)

    def orders_get(self, symbol):
        return (type("Order", (), {"ticket": 2, "comment": "other"})(),)


def test_reconciliation_is_read_only_and_matches_only_the_expected_setup() -> None:
    result = MT5ExecutionMonitor(ReconcileMT5()).reconcile_setup("setup-1", "XAUUSD")

    assert result.matched
    assert result.open_position_tickets == (1,)
    assert result.pending_order_tickets == ()


def test_demo_harness_rejects_non_demo_or_blocked_profiles() -> None:
    profile = AccountProfile("demo", 42, "Deriv-Demo", "C:/MT5/terminal64.exe", ("XAUUSD",), AccountMode.EXECUTION, STAMP, datetime(2026, 12, 3, tzinfo=UTC), STAMP)
    blocked = ExecutionPermit(False, "demo", "locked", None, STAMP, "Global execution is disabled by configuration.")

    with pytest.raises(ExecutionBlocked, match="disabled"):
        DemoExecutionTestEngine().require_demo_ready(profile, blocked)


def test_daily_equity_baseline_persists_first_seen_equity_per_utc_day() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ExecutionSafetyRepository(database.connection)

    first = repository.get_or_record_daily_start_equity(STAMP.date(), 10_000.0, STAMP)
    later = repository.get_or_record_daily_start_equity(STAMP.date(), 9_850.0, STAMP)
    next_day = repository.get_or_record_daily_start_equity((STAMP.date().replace(day=4)), 9_850.0, STAMP)

    assert first == 10_000.0
    assert later == 10_000.0
    assert next_day == 9_850.0


def test_reconcile_pending_uses_persisted_baseline_and_skips_rejected() -> None:
    class MonitorMT5:
        def account_info(self):
            return type("Account", (), {"equity": 9_920.0})()

        def symbol_info_tick(self, symbol):
            return type("Tick", (), {"ask": 3555.16, "bid": 3555.00})()

        def symbol_info(self, symbol):
            return type("Info", (), {"point": 0.01})()

        def history_deals_get(self, start, end):
            return (type("Deal", (), {"profit": -80.0, "commission": 0.0, "swap": 0.0})(),)

        def positions_get(self, symbol):
            return (type("Position", (), {"ticket": 11, "comment": "ALIF:setup-open"})(),)

        def orders_get(self, symbol):
            return ()

    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = ExecutionSafetyRepository(database.connection)
    repository.get_or_record_daily_start_equity(STAMP.date(), 10_000.0, STAMP)
    repository.claim_setup("setup-open", STAMP)
    repository.mark_setup("setup-open", "SUBMITTED", 11, STAMP)
    repository.claim_setup("setup-bad", STAMP)
    repository.mark_setup("setup-bad", "REJECTED", None, STAMP)

    monitor = MT5ExecutionMonitor(MonitorMT5())
    snapshot = monitor.risk_snapshot("XAUUSD", now=STAMP, safety_repository=repository)
    reconciliations = monitor.reconcile_pending("XAUUSD", repository)

    assert snapshot.daily_start_equity == 10_000.0
    assert snapshot.realized_pnl_today == -80.0
    assert round(snapshot.spread_points, 2) == 16.0
    assert len(reconciliations) == 1
    assert reconciliations[0].setup_id == "setup-open"
    assert reconciliations[0].matched
    assert reconciliations[0].open_position_tickets == (11,)
