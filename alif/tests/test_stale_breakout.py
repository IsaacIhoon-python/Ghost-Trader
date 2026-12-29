from datetime import datetime, timedelta, timezone

from app.h1_breakout_validator import next_h1_boundary
from domain.atr import ATRResult
from domain.candle import Candle
from domain.enums import Session, SwingClassification, SwingType, TradeDirection, VolatilityState
from domain.market_state import MarketState
from domain.swing import SwingPoint
from domain.trade import ContractSpec
from engines.stale_breakout_engine import StaleBreakoutConfig, StaleBreakoutEngine


UTC = timezone.utc
CONTRACT = ContractSpec("XAUUSD", point=0.01, contract_size=100.0, volume_min=0.01, volume_max=10.0, volume_step=0.01, leverage=1000)


def _candle(ts: datetime, o: float, h: float, l: float, c: float, spread: float = 0.0) -> Candle:
    return Candle(timestamp=ts, open=o, high=h, low=l, close=c, spread=spread)


def _state(candles: list[Candle], swings: tuple[SwingPoint, ...], atr_val: float = 10.0) -> MarketState:
    return MarketState(
        symbol="XAUUSD",
        timeframe="H1",
        as_of=candles[-1].timestamp,
        candles=tuple(candles),
        atr=ATRResult(atr_val, VolatilityState.HIGH, 14, candles[-1].timestamp),
        session=Session.LONDON,
        swings=swings,
        atr_values=tuple(atr_val for _ in candles),
    )


def test_detects_only_breaks_of_sufficiently_aged_swings() -> None:
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    swing = SwingPoint("sh-1", t0, t0, 2000.0, SwingType.HIGH, SwingClassification.MAJOR, 2.0, Session.LONDON)
    candles = [
        _candle(t0, 1995, 2000, 1990, 1995),
        _candle(t0 + timedelta(hours=24), 1996, 2005, 1995, 2002),  # too fresh (<120h)
    ]
    engine = StaleBreakoutEngine(StaleBreakoutConfig(min_age_hours=120.0))
    assert engine.detect_signals(_state(candles, (swing,)), CONTRACT.point) == []

    stale_candles = [
        _candle(t0, 1995, 2000, 1990, 1995),
        _candle(t0 + timedelta(hours=120), 1996, 2005, 1995, 2002),  # exactly 120h -> accepted
    ]
    signals = engine.detect_signals(_state(stale_candles, (swing,)), CONTRACT.point)
    assert len(signals) == 1
    sig = signals[0]
    assert sig.direction is TradeDirection.LONG
    assert sig.stop_price == 2002.0 - 15.0
    assert sig.target_price == 2002.0 + 30.0


def test_signal_detection_is_strictly_causal_under_future_truncation() -> None:
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    swing = SwingPoint("sl-1", t0, t0, 2000.0, SwingType.LOW, SwingClassification.MAJOR, 2.0, Session.LONDON)
    prefix = [
        _candle(t0, 2005, 2010, 2000, 2005),
        _candle(t0 + timedelta(hours=150), 2002, 2003, 1995, 1998),
    ]
    extended = prefix + [_candle(t0 + timedelta(hours=160), 1998, 2500, 1500, 2200)]
    engine = StaleBreakoutEngine(StaleBreakoutConfig(min_age_hours=120.0))
    assert engine.detect_signals(_state(prefix, (swing,)), CONTRACT.point) == engine.detect_signals(
        _state(extended, (swing,)), CONTRACT.point
    )


def test_simulation_applies_symmetric_spread_slippage_and_wednesday_triple_swap() -> None:
    # 2026-01-07 is a Wednesday (weekday == 2) -> overnight to Thursday counts as 3 swap nights.
    wed = datetime(2026, 1, 7, 12, tzinfo=UTC)
    thu = datetime(2026, 1, 8, 12, tzinfo=UTC)
    swing = SwingPoint("sh-1", wed - timedelta(days=10), wed - timedelta(days=10), 2000.0, SwingType.HIGH, SwingClassification.MAJOR, 2.0, Session.LONDON)
    candles = [
        _candle(wed - timedelta(days=10), 1995, 2000, 1990, 1995),
        _candle(wed, 1999, 2003, 1998, 2002, spread=20.0),  # $0.20 spread -> half=$0.10
        _candle(thu, 2002, 2035, 2001, 2033, spread=20.0),  # hits target=2032.0
    ]
    engine = StaleBreakoutEngine(StaleBreakoutConfig(min_age_hours=120.0, slippage_points=1.0, commission_per_lot_round_trip=0.0))
    signals = engine.detect_signals(_state(candles, (swing,), atr_val=10.0), CONTRACT.point)
    trades = engine.simulate(candles, signals, CONTRACT)
    assert len(trades) == 1
    t = trades[0]
    assert t.outcome == "TARGET"
    # Entry = 2002 + 0.10 + 0.01 = 2002.11; Exit = 2032 - 0.10 - 0.01 = 2031.89
    assert round(t.entry_price, 2) == 2002.11
    assert round(t.exit_price, 2) == 2031.89
    # Wednesday triple swap: 3 * -45 * 0.01 * 100 * 0.01 = -1.35
    assert t.swap == -1.35
    assert round(t.net_pnl, 2) == round((2031.89 - 2002.11) - 1.35, 2)


def test_simulation_marks_same_bar_sl_tp_as_ambiguous() -> None:
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    swing = SwingPoint("sh-1", t0, t0, 2000.0, SwingType.HIGH, SwingClassification.MAJOR, 2.0, Session.LONDON)
    candles = [
        _candle(t0, 1995, 2000, 1990, 1995),
        _candle(t0 + timedelta(hours=130), 1999, 2003, 1998, 2002),
        _candle(t0 + timedelta(hours=131), 2002, 2050, 1950, 2000),  # hits both SL and TP
    ]
    engine = StaleBreakoutEngine(StaleBreakoutConfig(min_age_hours=120.0))
    signals = engine.detect_signals(_state(candles, (swing,), atr_val=10.0), CONTRACT.point)
    trade = engine.simulate(candles, signals, CONTRACT)[0]
    assert trade.ambiguous is True
    assert trade.outcome == "AMBIGUOUS"
    assert trade.exit_price is None


def test_next_h1_boundary_is_strictly_in_the_future() -> None:
    from app.h1_breakout_validator import next_timeframe_boundary

    now = datetime(2026, 12, 29, 22, 45, 13, tzinfo=UTC)
    assert next_h1_boundary(now) == datetime(2026, 12, 29, 23, 0, tzinfo=UTC)
    exact_hour = datetime(2026, 12, 29, 23, 0, tzinfo=UTC)
    assert next_h1_boundary(exact_hour) == datetime(2026, 12, 30, 0, 0, tzinfo=UTC)
    assert next_timeframe_boundary(now, 4) == datetime(2026, 12, 30, 0, 0, tzinfo=UTC)
    assert next_timeframe_boundary(datetime(2026, 12, 29, 20, 0, tzinfo=UTC), 4) == datetime(2026, 12, 30, 0, 0, tzinfo=UTC)
