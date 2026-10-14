from collections.abc import Sequence
from dataclasses import replace

from domain.candle import Candle
from domain.trade import ContractSpec
from research.backtester import BacktestConfig, EventDrivenBacktester
from engines.liquidity_engine import LiquidityConfig, LiquidityEngine
from engines.market_state_engine import MarketStateEngine
from engines.crt_engine import CRTConfig, CRTEngine
from research.event_study import EventStudyConfig, EventStudyEngine
from research.signal_selection import SignalSelectionConfig, select_independent_events
from research.validation import ValidationConfig
from repositories.crt_repository import CRTRepository
from repositories.liquidity_event_repository import LiquidityEventRepository
from repositories.liquidity_repository import LiquidityRepository
from repositories.experiment_repository import ExperimentRepository
from reports.crt_report import CRTSetupReport
from reports.backtest_report import BacktestReport
from reports.event_study_report import EventStudyReport
from reports.liquidity_report import RankedLiquidityReport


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
        self.renderer = RankedLiquidityReport()
        self.crt_renderer = CRTSetupReport()
        self.event_renderer = EventStudyReport()
        self.backtest_renderer = BacktestReport()

    def analyze(
        self, symbol: str, timeframe: str, candles: Sequence[Candle], contract: ContractSpec | None = None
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
        events = self.event_study.analyze(state, liquidity_report.levels)
        backtest_events = self.backtest_event_study.analyze(state, liquidity_report.levels)
        selected_events = select_independent_events(
            backtest_events, liquidity_report.levels, self.signal_selection, self.liquidity_config
        )
        self.repository.save_report(liquidity_report)
        self.crt_repository.save_many(setups)
        self.event_repository.save_many(events)
        backtest = "BACKTEST\n" + "=" * 86 + "\nContract details unavailable; backtest not run."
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
        return "\n\n".join(
            (self.renderer.render(liquidity_report), self.crt_renderer.render(setups), self.event_renderer.render(events), backtest)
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
