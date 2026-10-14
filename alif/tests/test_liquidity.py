from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from domain.atr import ATRResult
from domain.candle import Candle
from domain.enums import CRTSetupStatus, EventOutcomeStatus, LiquidityType, PathType, Session, SwingClassification, SwingType, TradeDirection, VolatilityState
from domain.liquidity import LiquidityLevel
from domain.trade import ContractSpec, SimulatedTrade
from domain.market_state import MarketState
from domain.swing import SwingPoint
from engines.atr_engine import ATREngine
from engines.daily_liquidity_engine import DailyLiquidityEngine
from engines.liquidity_engine import LiquidityConfig, LiquidityEngine
from engines.swing_engine import SwingEngine
from engines.weekly_liquidity_engine import WeeklyLiquidityEngine
from engines.crt_engine import CRTConfig, CRTEngine
from research.event_study import EventStudyConfig, EventStudyEngine
from research.backtester import BacktestConfig, EventDrivenBacktester
from research.statistics import bootstrap_expectancy_interval, metrics, monte_carlo_terminal_equity
from research.walk_forward import chronological_split
from research.signal_selection import SignalSelectionConfig, select_independent_events
from research.validation import ValidationConfig, chronological_time_holdout
from app.liquidity_research import LiquidityResearchService
from infrastructure.database.database import Database
from repositories.crt_repository import CRTRepository
from repositories.liquidity_event_repository import LiquidityEventRepository
from repositories.liquidity_repository import LiquidityRepository
from repositories.experiment_repository import ExperimentRepository
from reports.liquidity_report import RankedLiquidityReport


UTC = timezone.utc


def candle(
    timestamp: datetime,
    high: float,
    low: float,
    close: float | None = None,
    open_price: float | None = None,
) -> Candle:
    close = close if close is not None else (high + low) / 2
    return Candle(
        timestamp=timestamp,
        open=close if open_price is None else open_price,
        high=high,
        low=low,
        close=close,
    )


def state(candles, swings=(), atr_value=2.0) -> MarketState:
    as_of = candles[-1].timestamp
    return MarketState(
        symbol="XAUUSD",
        timeframe="M5",
        as_of=as_of,
        candles=tuple(candles),
        atr=ATRResult(atr_value, VolatilityState.NORMAL, period=14, as_of=as_of),
        session=Session.LONDON,
        swings=tuple(swings),
    )


def test_candle_requires_aware_timestamp_and_normalizes_to_utc():
    with pytest.raises(ValueError, match="timezone-aware"):
        candle(datetime(2026, 1, 1), 2, 1)

    offset_time = datetime(2026, 1, 1, 1, tzinfo=timezone(timedelta(hours=1)))
    assert candle(offset_time, 2, 1).timestamp == datetime(2026, 1, 1, tzinfo=UTC)


def test_wilder_atr_at_a_historical_index_does_not_use_future_candles():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [
        candle(start + timedelta(minutes=index), 10 + index, 8 + index)
        for index in range(7)
    ]
    # A future outlier must not affect the ATR at index 4.
    candles[-1] = candle(start + timedelta(minutes=6), 1000, 1)
    engine = ATREngine()

    historical = engine.calculate(candles, period=2, end_index=4)
    prefix_only = engine.calculate(candles[:5], period=2)

    assert historical.value == prefix_only.value
    assert historical.as_of == candles[4].timestamp


def test_wilder_atr_series_matches_the_causal_historical_calculation():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [candle(start + timedelta(minutes=index), 10 + index, 8 + index) for index in range(7)]
    engine = ATREngine()
    values = engine.wilder_values(candles, period=2)
    assert values[:2] == [None, None]
    assert values[4] == engine.calculate(candles, period=2, end_index=4).value


def test_swing_engine_emits_only_confirmed_stable_pivots():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [
        candle(start + timedelta(minutes=index), high, high - 2, high - 1)
        for index, high in enumerate([10, 11, 12, 15, 12, 11, 10])
    ]
    engine = SwingEngine()

    swings = engine.detect(candles, atr=2.0, symbol="XAUUSD", timeframe="M5")

    assert len(swings) == 1
    pivot = swings[0]
    assert pivot.swing_type is SwingType.HIGH
    assert pivot.timestamp == candles[3].timestamp
    assert pivot.confirmed_at == candles[5].timestamp
    assert pivot.swing_id == engine.detect(candles, atr=2.0, symbol="XAUUSD", timeframe="M5")[0].swing_id


def test_daily_and_weekly_levels_exclude_current_incomplete_periods():
    candles = [
        candle(datetime(2026, 1, 5, 23, tzinfo=UTC), 105, 95),
        candle(datetime(2026, 1, 6, 23, tzinfo=UTC), 106, 94),
        candle(datetime(2026, 1, 12, 10, tzinfo=UTC), 999, 1),
    ]
    market_state = state(candles)

    daily = DailyLiquidityEngine().detect(market_state, lookback_days=5)
    weekly = WeeklyLiquidityEngine().detect(market_state, lookback_weeks=5)

    assert {level.price for level in daily} == {105, 95, 106, 94}
    assert {level.liquidity_type for level in weekly} == {
        LiquidityType.WEEKLY_HIGH,
        LiquidityType.WEEKLY_LOW,
    }
    assert {level.price for level in weekly} == {106, 94}


def test_liquidity_pipeline_clusters_scores_ranks_and_persists_idempotently():
    candles = [
        candle(datetime(2026, 1, 5, 23, tzinfo=UTC), 101, 90),
        candle(datetime(2026, 1, 6, 23, tzinfo=UTC), 102, 91),
        candle(datetime(2026, 1, 12, 10, tzinfo=UTC), 103, 92),
    ]
    swings = [
        SwingPoint("high-a", candles[0].timestamp, candles[0].timestamp, 100.0, SwingType.HIGH,
                   SwingClassification.MAJOR, 2.0, Session.LONDON),
        SwingPoint("high-b", candles[1].timestamp, candles[1].timestamp, 100.1, SwingType.HIGH,
                   SwingClassification.INTERMEDIATE, 1.5, Session.LONDON),
    ]
    config = LiquidityConfig(
        equal_tolerance_atr=0.1,
        cluster_distance_atr=0.2,
        daily_lookback_days=2,
        weekly_lookback_weeks=2,
    )
    report = LiquidityEngine(config).build(state(candles, swings, atr_value=2.0))

    assert any(level.liquidity_type is LiquidityType.EQUAL_HIGH for level in report.levels)
    assert report.clusters
    assert list(report.ranked_levels) == sorted(
        report.levels,
        key=lambda level: (-level.liquidity_score, level.created_at, level.liquidity_id),
    )
    assert "RANKED LIQUIDITY MAP" in RankedLiquidityReport().render(report)

    database = Database(":memory:")
    connection = database.connect()
    database.initialize()
    repository = LiquidityRepository(connection)
    repository.save_report(report)
    repository.save_report(report)

    level_count = connection.execute("SELECT COUNT(*) FROM liquidity_levels").fetchone()[0]
    cluster_count = connection.execute("SELECT COUNT(*) FROM liquidity_clusters").fetchone()[0]
    assert level_count == len(report.levels)
    assert cluster_count == len(report.clusters)
    assert repository.ranked() == list(report.ranked_levels)


def test_research_service_wires_snapshot_to_ranked_report_without_execution():
    start = datetime(2026, 1, 5, tzinfo=UTC)
    candles = [
        candle(start + timedelta(minutes=index), high, high - 2, high - 1)
        for index, high in enumerate([10, 12, 11, 13, 11, 12, 10])
    ]
    database = Database(":memory:")
    connection = database.connect()
    database.initialize()
    service = LiquidityResearchService(
        connection,
        {"atr": {"period": 2}, "swing": {"length": 1}, "liquidity": {}},
    )

    rendered = service.analyze("XAUUSD", "M5", candles)

    assert "RANKED LIQUIDITY MAP" in rendered
    assert "CRT RESEARCH SETUPS" in rendered
    assert connection.execute("SELECT COUNT(*) FROM liquidity_levels").fetchone()[0] > 0


def crt_fixture(invalidate: bool = False):
    candles = [candle(datetime(2026, 1, 5, 23, 55, tzinfo=UTC), 110, 90, 100)]
    london_start = datetime(2026, 1, 6, 8, tzinfo=UTC)
    candles.extend(
        candle(london_start + timedelta(minutes=5 * index), 104, 98, 101)
        for index in range(12)
    )
    candles.extend(
        [
            candle(datetime(2026, 1, 6, 13, 0, tzinfo=UTC), 101, 89, 100, 99),
            candle(datetime(2026, 1, 6, 13, 5, tzinfo=UTC), 102, 99, 101, 100),
            candle(datetime(2026, 1, 6, 13, 10, tzinfo=UTC), 103, 101, 102, 101),
            candle(datetime(2026, 1, 6, 13, 15, tzinfo=UTC), 106, 103, 105, 103),
            candle(datetime(2026, 1, 6, 13, 20, tzinfo=UTC), 106, 88 if invalidate else 104, 105, 104),
        ]
    )
    return candles


def test_crt_engine_is_causal_and_persists_a_ready_setup_idempotently():
    candles = crt_fixture()
    engine = CRTEngine(CRTConfig())

    assert engine.detect(state(candles[:16], atr_value=2.0)) == []
    setups = engine.detect(state(candles, atr_value=2.0))

    assert len(setups) == 1
    setup = setups[0]
    assert setup.status is CRTSetupStatus.READY
    assert setup.sweep_at == datetime(2026, 1, 6, 13, tzinfo=UTC)
    assert setup.structure_at == datetime(2026, 1, 6, 13, 15, tzinfo=UTC)
    assert (setup.entry_price, setup.stop_loss, setup.target_price) == (102.5, 88.8, 110)

    database = Database(":memory:")
    connection = database.connect()
    database.initialize()
    repository = CRTRepository(connection)
    repository.save_many(setups)
    repository.save_many(setups)
    assert connection.execute("SELECT COUNT(*) FROM crt_setups").fetchone()[0] == 1
    assert repository.ready() == setups


def test_crt_engine_marks_a_setup_invalid_when_its_stop_is_breached():
    setups = CRTEngine(CRTConfig()).detect(state(crt_fixture(invalidate=True), atr_value=2.0))

    assert len(setups) == 1
    assert setups[0].status is CRTSetupStatus.INVALIDATED
    assert setups[0].invalidated_at == datetime(2026, 1, 6, 13, 20, tzinfo=UTC)


def event_fixture(ambiguous: bool = False):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [
        candle(start, 105, 95, 100),
        candle(start + timedelta(minutes=5), 101, 100, 100.5),
        candle(start + timedelta(minutes=10), 101, 98, 101, 99),
        candle(start + timedelta(minutes=15), 105 if ambiguous else 102, 97 if ambiguous else 100, 101),
        candle(start + timedelta(minutes=20), 105, 101, 104),
    ]
    level = LiquidityLevel(
        liquidity_id="low-level",
        symbol="XAUUSD",
        timeframe="M5",
        liquidity_type=LiquidityType.SWING_LOW,
        price=100,
        created_at=start,
        source_swing_ids=(),
        strength=1.0,
    )
    return candles, level


def test_event_study_measures_causal_sweep_outcome_and_persists_idempotently():
    candles, level = event_fixture()
    engine = EventStudyEngine(EventStudyConfig(outcome_bars=10, stop_buffer_atr=0.1, atr_period=2))

    assert engine.analyze(state(candles[:3], atr_value=2.0), (level,)) == []
    events = engine.analyze(state(candles, atr_value=2.0), (level,))

    assert len(events) == 1
    event = events[0]
    assert event.first_known_at == candles[2].timestamp
    assert event.outcome_status is EventOutcomeStatus.TARGET
    assert event.path_type is PathType.IMMEDIATE_EXPANSION
    assert (event.mfe, event.mae) == (4, 1)
    assert event.time_to_target_seconds == 600
    assert event.time_to_invalidation_seconds is None

    database = Database(":memory:")
    connection = database.connect()
    database.initialize()
    repository = LiquidityEventRepository(connection)
    repository.save_many(events)
    repository.save_many(events)
    assert connection.execute("SELECT COUNT(*) FROM liquidity_events").fetchone()[0] == 1
    assert repository.all() == events


def test_event_study_marks_same_bar_stop_and_target_as_ambiguous():
    candles, level = event_fixture(ambiguous=True)
    event = EventStudyEngine(EventStudyConfig(outcome_bars=10, atr_period=2)).analyze(
        state(candles, atr_value=2.0), (level,)
    )[0]

    assert event.outcome_status is EventOutcomeStatus.AMBIGUOUS
    assert event.time_to_target_seconds == event.time_to_invalidation_seconds == 300


def test_event_driven_backtest_applies_costs_and_replays_only_after_known_event():
    candles, level = event_fixture()
    events = EventStudyEngine(EventStudyConfig(outcome_bars=10, atr_period=2)).analyze(
        state(candles, atr_value=2.0), (level,)
    )
    contract = ContractSpec("XAUUSD", point=1.0, contract_size=1.0, volume_min=0.01, volume_max=10, volume_step=0.01, leverage=100)
    trades = EventDrivenBacktester(
        BacktestConfig(volume=1, slippage_points=0, commission_per_lot_round_trip=0.1)
    ).run(tuple(candles), events, contract)

    assert len(trades) == 1
    trade = trades[0]
    assert (trade.entered_at, trade.exited_at, trade.outcome) == (candles[2].timestamp, candles[4].timestamp, "TARGET")
    assert (trade.gross_pnl, trade.commission, trade.net_pnl) == (3.2, 0.1, 3.1)
    assert metrics(trades, 10_000).expectancy == 3.1


def test_backtest_statistics_and_walk_forward_are_deterministic():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    trades = [
        SimulatedTrade(str(index), TradeDirection.LONG,
                       start + timedelta(minutes=index), start + timedelta(minutes=index + 1), 100, 101,
                       99, 101, pnl, 0, pnl, 1, "TARGET")
        for index, pnl in enumerate([1.0, -0.5, 2.0, -1.0])
    ]

    assert bootstrap_expectancy_interval(trades, samples=50, seed=1) == bootstrap_expectancy_interval(trades, samples=50, seed=1)
    assert monte_carlo_terminal_equity(trades, 100, runs=50, seed=1) == monte_carlo_terminal_equity(trades, 100, runs=50, seed=1)
    split = chronological_split(trades, 100, train_fraction=0.5)
    assert split is not None
    assert (split.train.closed_trades, split.out_of_sample.closed_trades) == (2, 2)


def test_signal_selection_deduplicates_overlapping_levels_by_score():
    candles, low_level = event_fixture()
    event = EventStudyEngine(EventStudyConfig(outcome_bars=10, atr_period=2)).analyze(
        state(candles, atr_value=2.0), (low_level,)
    )[0]
    stronger_level = replace(low_level, liquidity_id="stronger-low", liquidity_score=0.9)
    weaker_level = replace(low_level, liquidity_score=0.2)
    stronger_event = replace(event, event_id="stronger-event", liquidity_id="stronger-low")
    selected = select_independent_events(
        [event, stronger_event], (weaker_level, stronger_level), SignalSelectionConfig()
    )

    assert selected == [stronger_event]

    assert select_independent_events(
        [stronger_event],
        (stronger_level,),
        SignalSelectionConfig(require_structure=True, allowed_sessions=("ASIA",)),
    ) == []
    confirmed = replace(stronger_event, structure_at=stronger_event.first_known_at)
    assert select_independent_events(
        [confirmed],
        (stronger_level,),
        SignalSelectionConfig(require_structure=True, allowed_sessions=("ASIA",)),
    ) == [confirmed]


def test_causal_selection_does_not_use_a_future_ranked_score():
    candles, level = event_fixture()
    event = EventStudyEngine(EventStudyConfig(outcome_bars=10, atr_period=2)).analyze(
        state(candles, atr_value=2.0), (level,)
    )[0]
    stale = replace(
        level,
        created_at=level.created_at - timedelta(days=90),
        strength=0.1,
        liquidity_score=1.0,
    )
    causal_config = LiquidityConfig(freshness_half_life_hours=24)
    assert select_independent_events(
        [event], (stale,), SignalSelectionConfig(min_liquidity_score=0.5), causal_config
    ) == []


def test_structure_required_signal_enters_only_after_confirmation():
    candles, level = event_fixture()
    candles.append(candle(candles[-1].timestamp + timedelta(minutes=5), 106, 103, 105, 104))
    events = EventStudyEngine(
        EventStudyConfig(outcome_bars=10, entry_requires_structure=True, displacement_atr=0.0, atr_period=2)
    ).analyze(state(candles, atr_value=2.0), (level,))
    assert len(events) == 1
    event = events[0]
    assert event.structure_at is not None
    assert event.first_known_at == event.structure_at
    assert event.first_known_at > event.swept_at


def test_time_holdout_is_date_based_and_rejects_an_insufficient_sample():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = [candle(start + timedelta(minutes=index), 101, 99) for index in range(10)]
    trades = [
        SimulatedTrade("train", TradeDirection.LONG, candles[1].timestamp, candles[2].timestamp, 100, 101, 99, 101, 1, 0, 1, 1, "TARGET"),
        SimulatedTrade("crossing", TradeDirection.LONG, candles[6].timestamp, candles[8].timestamp, 100, 101, 99, 101, 1, 0, 1, 1, "TARGET"),
        SimulatedTrade("oos", TradeDirection.LONG, candles[8].timestamp, candles[9].timestamp, 100, 101, 99, 101, 1, 0, 1, 1, "TARGET"),
    ]
    result = chronological_time_holdout(candles, trades, 100, ValidationConfig(oos_fraction=0.3, min_oos_closed_trades=2))
    assert result is not None
    assert result.cutoff == candles[7].timestamp
    assert (result.train.closed_trades, result.out_of_sample.closed_trades) == (1, 1)
    assert result.discarded_crossing_trades == 1
    assert result.passed is False


def test_experiment_lock_is_idempotent_and_rejects_strategy_mutation():
    database = Database(":memory:")
    connection = database.connect()
    database.initialize()
    repository = ExperimentRepository(connection)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    first = repository.lock_or_get("test-v1", {"threshold": 0.5}, start)
    repeated = repository.lock_or_get("test-v1", {"threshold": 0.5}, start + timedelta(days=1))
    assert repeated == first
    with pytest.raises(ValueError, match="locked with different settings"):
        repository.lock_or_get("test-v1", {"threshold": 0.6}, start)
