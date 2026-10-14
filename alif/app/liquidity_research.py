from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256

from domain.candle import Candle
from domain.trade import ContractSpec
from research.backtester import BacktestConfig, EventDrivenBacktester
from engines.liquidity_engine import LiquidityConfig, LiquidityEngine
from engines.market_state_engine import MarketStateEngine
from engines.crt_engine import CRTConfig, CRTEngine
from engines.confluence_engine import ConfluenceEngine
from engines.fvg_engine import FVGEngine
from engines.fvg_lifecycle_engine import FVGLifecycleEngine
from engines.order_block_engine import OrderBlockEngine
from engines.order_block_lifecycle_engine import OrderBlockLifecycleEngine
from engines.structure_freshness_engine import StructureFreshnessEngine
from engines.session_context_engine import SessionContextEngine
from research.event_study import EventStudyConfig, EventStudyEngine
from research.signal_selection import SignalSelectionConfig, select_independent_events
from research.validation import ValidationConfig
from repositories.crt_repository import CRTRepository
from repositories.liquidity_event_repository import LiquidityEventRepository
from repositories.liquidity_repository import LiquidityRepository
from repositories.experiment_repository import ExperimentRepository
from repositories.research_snapshot_repository import ResearchSnapshotRepository
from repositories.research_experiment_repository import ResearchExperimentRepository
from repositories.account_profile_repository import AccountProfileRepository
from reports.crt_report import CRTSetupReport
from reports.backtest_report import BacktestReport
from reports.event_study_report import EventStudyReport
from reports.liquidity_report import RankedLiquidityReport
from reports.market_structure_report import MarketStructureReport
from reports.session_context_report import SessionContextReport
from reports.research_snapshot_report import ResearchSnapshotReport
from reports.snapshot_comparison_report import SnapshotComparisonReport
from reports.research_experiment_report import ResearchExperimentReport
from reports.account_profile_report import AccountProfileReport
from domain.enums import FairValueGapStatus, OrderBlockStatus
from domain.research_snapshot import ResearchSnapshot
from domain.research_experiment import ResearchExperiment
from domain.data_health import MarketDataHealth
from research.validation import chronological_time_holdout
from research.snapshot_comparison import compare_snapshots
from domain.enums import ResearchExperimentStatus


class LiquidityResearchService:
    """Coordinates research only; it has no order-management dependency."""

    def __init__(self, connection, config: dict) -> None:
        self.config = config
        liquidity = config.get("liquidity", {})
        self.atr_period = config.get("atr", {}).get("period", 14)
        self.swing_length = config.get("swing", {}).get("length", 2)
        self.state_engine = MarketStateEngine()
        self.liquidity_config = LiquidityConfig(**liquidity)
        self.liquidity_engine = LiquidityEngine(self.liquidity_config)
        self.crt_engine = CRTEngine(CRTConfig(**config.get("crt", {})))
        self.session_context_engine = SessionContextEngine(self.crt_engine.config)
        self.order_block_engine = OrderBlockEngine()
        self.order_block_lifecycle_engine = OrderBlockLifecycleEngine()
        self.fvg_engine = FVGEngine()
        self.fvg_lifecycle_engine = FVGLifecycleEngine()
        self.confluence_engine = ConfluenceEngine()
        self.structure_freshness_engine = StructureFreshnessEngine()
        event_config = dict(config.get("event_study", {}))
        event_config.setdefault("atr_period", self.atr_period)
        self.event_study = EventStudyEngine(EventStudyConfig(**event_config))
        self.signal_selection = SignalSelectionConfig(**config.get("signal_selection", {}))
        confirmation_config = dict(event_config)
        confirmation_config["entry_requires_structure"] = self.signal_selection.require_structure
        self.backtest_event_study = EventStudyEngine(EventStudyConfig(**confirmation_config))
        self.validation = ValidationConfig(**config.get("validation", {}))
        backtest = config.get("backtest", {})
        self.backtester = EventDrivenBacktester(
            BacktestConfig(**{key: value for key, value in backtest.items() if key in BacktestConfig.__dataclass_fields__})
        )
        self.bootstrap_samples = backtest.get("bootstrap_samples", 500)
        self.monte_carlo_runs = backtest.get("monte_carlo_runs", 500)
        self.hypotheses = backtest.get("hypotheses", 1)
        self.repository = LiquidityRepository(connection)
        self.crt_repository = CRTRepository(connection)
        self.event_repository = LiquidityEventRepository(connection)
        self.experiment_repository = ExperimentRepository(connection)
        self.snapshot_repository = ResearchSnapshotRepository(connection)
        self.experiment_registry = ResearchExperimentRepository(connection)
        self.account_profiles = AccountProfileRepository(connection)
        self.renderer = RankedLiquidityReport()
        self.crt_renderer = CRTSetupReport()
        self.event_renderer = EventStudyReport()
        self.backtest_renderer = BacktestReport()
        self.market_structure_renderer = MarketStructureReport()
        self.session_context_renderer = SessionContextReport()
        self.snapshot_renderer = ResearchSnapshotReport()
        self.snapshot_comparison_renderer = SnapshotComparisonReport()
        self.experiment_registry_renderer = ResearchExperimentReport()
        self.account_profile_renderer = AccountProfileReport()
        self._register_future_experiments()

    def analyze(
        self,
        symbol: str,
        timeframe: str,
        candles: Sequence[Candle],
        contract: ContractSpec | None = None,
        health: MarketDataHealth | None = None,
    ) -> str:
        state = self.state_engine.build(
            symbol=symbol,
            timeframe=timeframe,
            candles=candles,
            atr_period=self.atr_period,
            swing_left_bars=self.swing_length,
            swing_right_bars=self.swing_length,
        )
        experiment_lock = self.experiment_repository.lock_or_get(
            self.validation.experiment_id, self._strategy_payload(symbol, timeframe), state.as_of
        )
        validation = replace(self.validation, oos_start_at=experiment_lock.oos_start_at)
        liquidity_report = self.liquidity_engine.build(state)
        setups = self.crt_engine.detect(state)
        structure_report = self._market_structure_report(state)
        session_context_report = self.session_context_renderer.render(self.session_context_engine.assess(state.as_of))
        events = self.event_study.analyze(state, liquidity_report.levels)
        backtest_events = self.backtest_event_study.analyze(state, liquidity_report.levels)
        selected_events = select_independent_events(
            backtest_events, liquidity_report.levels, self.signal_selection, self.liquidity_config
        )
        self.repository.save_report(liquidity_report)
        self.crt_repository.save_many(setups)
        self.event_repository.save_many(events)
        backtest = "BACKTEST\n" + "=" * 86 + "\nContract details unavailable; backtest not run."
        trades = []
        if contract is not None:
            trades = self.backtester.run(state.candles, selected_events, contract)
            backtest = self.backtest_renderer.render(
                trades,
                self.backtester.config.initial_balance,
                self.bootstrap_samples,
                self.monte_carlo_runs,
                self.hypotheses,
                state.candles,
                validation,
            )
        snapshot = self._snapshot(
            state, liquidity_report, setups, events, trades, validation, health
        )
        self.snapshot_repository.save(snapshot)
        previous_snapshot = self.snapshot_repository.latest_before(snapshot)
        snapshot_comparison = None if previous_snapshot is None else compare_snapshots(previous_snapshot, snapshot)
        return "\n\n".join(
            (
                self.renderer.render(liquidity_report),
                structure_report,
                session_context_report,
                self.crt_renderer.render(setups),
                self.event_renderer.render(events),
                backtest,
                self.snapshot_renderer.render(snapshot),
                self.snapshot_comparison_renderer.render(snapshot_comparison),
                self.experiment_registry_renderer.render(self.experiment_registry.list_all()),
                self.account_profile_renderer.render(self.account_profiles.list_all()),
            )
        )

    def _register_future_experiments(self) -> None:
        self.experiment_registry.ensure_draft(
            ResearchExperiment(
                experiment_id="xauusd-m5-fvg-ob-confluence-v1",
                version="v1",
                strategy_family="FVG_ORDER_BLOCK_CONFLUENCE",
                description="Descriptive FVG and order-block overlap research; disabled pending a separate design and lock.",
                status=ResearchExperimentStatus.DRAFT,
                created_at=datetime(2026, 10, 15, tzinfo=timezone.utc),
            )
        )
        self.experiment_registry.ensure_draft(
            ResearchExperiment(
                experiment_id="xauusd-m5-timezone-aware-sessions-v1",
                version="v1",
                strategy_family="TIMEZONE_AWARE_SESSION_FILTER",
                description="DST-aware London and New York session classification; disabled pending a separate design and lock.",
                status=ResearchExperimentStatus.DRAFT,
                created_at=datetime(2026, 10, 15, tzinfo=timezone.utc),
            )
        )

    def _snapshot(self, state, liquidity_report, setups, events, trades, validation, health) -> ResearchSnapshot:
        holdout = chronological_time_holdout(state.candles, trades, self.backtester.config.initial_balance, validation)
        raw = "|".join((state.symbol, state.timeframe, state.as_of.isoformat(), str(len(state.candles))))
        return ResearchSnapshot(
            snapshot_id=sha256(raw.encode("utf-8")).hexdigest()[:24],
            symbol=state.symbol,
            timeframe=state.timeframe,
            as_of=state.as_of,
            input_started_at=state.candles[0].timestamp,
            input_candle_count=len(state.candles),
            data_fresh=False if health is None else health.fresh,
            data_gap_count=0 if health is None else len(health.gaps),
            liquidity_level_count=len(liquidity_report.levels),
            crt_setup_count=len(setups),
            event_count=len(events),
            oos_closed_trades=None if holdout is None else holdout.out_of_sample.closed_trades,
            oos_expectancy=None if holdout is None else holdout.out_of_sample.expectancy,
            validation_passed=None if holdout is None else holdout.passed,
            captured_at=datetime.now(timezone.utc),
        )

    def _market_structure_report(self, state) -> str:
        atr_values = self.state_engine.atr_engine.wilder_values(list(state.candles), period=self.atr_period)
        order_blocks = self.order_block_engine.detect(
            state.candles, tuple(value or 0.0 for value in atr_values)
        )
        fair_value_gaps = [
            gap for index in range(2, len(state.candles)) if (gap := self.fvg_engine.at(state.candles, index)) is not None
        ]
        block_lifecycles = self.order_block_lifecycle_engine.evaluate(order_blocks, state.candles)
        gap_lifecycles = self.fvg_lifecycle_engine.evaluate(fair_value_gaps, state.candles)
        active_blocks = [
            item.order_block for item in block_lifecycles if item.status is OrderBlockStatus.ACTIVE
        ]
        active_gaps = [
            item.fair_value_gap for item in gap_lifecycles if item.status is FairValueGapStatus.ACTIVE
        ]
        zones = self.confluence_engine.find(active_blocks, active_gaps)
        block_freshness = [
            self.structure_freshness_engine.assess(block.order_block_id, "ORDER_BLOCK", block.confirmed_at, state.as_of)
            for block in active_blocks
        ]
        gap_freshness = [
            self.structure_freshness_engine.assess(gap.fvg_id, "FVG", gap.formed_at, state.as_of) for gap in active_gaps
        ]
        zone_freshness = [
            self.structure_freshness_engine.assess(zone.zone_id, "CONFLUENCE", zone.first_confirmed_at, state.as_of)
            for zone in zones
        ]
        return self.market_structure_renderer.render(
            block_lifecycles, gap_lifecycles, zones, block_freshness, gap_freshness, zone_freshness
        )

    def _strategy_payload(self, symbol: str, timeframe: str) -> dict:
        """Only settings that change a trade decision belong in the forward lock."""
        return {
            "strategy_version": self.config.get("strategy_version", "unversioned"),
            "symbol": symbol,
            "timeframe": timeframe,
            "atr": self.config.get("atr", {}),
            "swing": self.config.get("swing", {}),
            "liquidity": self.config.get("liquidity", {}),
            "event_study": self.config.get("event_study", {}),
            "signal_selection": self.config.get("signal_selection", {}),
            "backtest": {
                key: value
                for key, value in self.config.get("backtest", {}).items()
                if key in BacktestConfig.__dataclass_fields__
            },
        }
