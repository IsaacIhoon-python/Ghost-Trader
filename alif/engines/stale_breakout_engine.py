"""Causal multi-day H1/H4 stale swing breakout continuation research engine.

Pure research and paper simulation only: it never imports MT5 or order routing.
"""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from domain.candle import Candle
from domain.enums import SwingType, TradeDirection
from domain.market_state import MarketState
from domain.trade import ContractSpec


@dataclass(frozen=True, slots=True)
class StaleBreakoutConfig:
    timeframe: str = "H1"
    swing_length: int = 2
    atr_period: int = 14
    min_age_hours: float = 120.0
    stop_atr_multiplier: float = 1.5
    target_r_multiple: float = 2.0
    max_hold_bars: int = 120
    min_stop_distance_points: float = 20.0
    slippage_points: float = 1.0
    commission_per_lot_round_trip: float = 0.0
    swap_long_points: float = -45.0
    swap_short_points: float = 20.0
    triple_swap_weekday: int = 2  # Wednesday rollover
    volume: float = 0.01
    initial_balance: float = 10_000.0

    def __post_init__(self) -> None:
        if self.swing_length < 1 or self.atr_period < 1 or self.max_hold_bars < 1:
            raise ValueError("Swing length, ATR period, and max_hold_bars must be positive.")
        if self.min_age_hours < 0 or self.stop_atr_multiplier <= 0 or self.target_r_multiple <= 0:
            raise ValueError("Age threshold cannot be negative; stop ATR and target R must be positive.")
        if self.slippage_points < 0 or self.commission_per_lot_round_trip < 0 or self.volume <= 0:
            raise ValueError("Costs cannot be negative and volume must be positive.")
        if self.initial_balance <= 0 or self.min_stop_distance_points < 0:
            raise ValueError("Initial balance must be positive and min stop distance non-negative.")


@dataclass(frozen=True, slots=True)
class StaleBreakoutSignal:
    signal_id: str
    swing_id: str
    direction: TradeDirection
    entry_index: int
    entered_at: datetime
    swing_confirmed_at: datetime
    level_price: float
    age_hours: float
    entry_mid: float
    stop_price: float
    target_price: float


@dataclass(frozen=True, slots=True)
class StaleBreakoutTrade:
    signal_id: str
    direction: TradeDirection
    entered_at: datetime
    exited_at: datetime | None
    entry_price: float
    exit_price: float | None
    stop_price: float
    target_price: float
    gross_pnl: float
    commission: float
    swap: float
    net_pnl: float
    r_multiple: float | None
    outcome: str
    ambiguous: bool = False


class StaleBreakoutEngine:
    """Detect and simulate first close-beyond breaks of aged confirmed swings."""

    def __init__(self, config: StaleBreakoutConfig | None = None) -> None:
        self.config = config or StaleBreakoutConfig()

    def detect_signals(self, state: MarketState, point: float) -> list[StaleBreakoutSignal]:
        if point <= 0:
            raise ValueError("Contract point must be positive.")
        candles = state.candles
        if not candles:
            return []
        timestamps = [candle.timestamp for candle in candles]
        min_stop_distance = self.config.min_stop_distance_points * point
        signals: list[StaleBreakoutSignal] = []

        for swing in state.swings:
            start = bisect_right(timestamps, swing.confirmed_at)
            if start >= len(candles):
                continue
            is_high = swing.swing_type is SwingType.HIGH
            level = swing.price
            for index in range(start, len(candles)):
                bar = candles[index]
                broken = bar.close > level if is_high else bar.close < level
                if not broken:
                    continue
                age_hours = (bar.timestamp - swing.confirmed_at).total_seconds() / 3600.0
                if age_hours >= self.config.min_age_hours:
                    atr = state.atr_values[index] if state.atr_values else state.atr.value
                    if atr is not None and atr > 0:
                        risk = atr * self.config.stop_atr_multiplier
                        if risk >= min_stop_distance:
                            direction = TradeDirection.LONG if is_high else TradeDirection.SHORT
                            entry_mid = bar.close
                            stop = entry_mid - risk if direction is TradeDirection.LONG else entry_mid + risk
                            target = (
                                entry_mid + risk * self.config.target_r_multiple
                                if direction is TradeDirection.LONG
                                else entry_mid - risk * self.config.target_r_multiple
                            )
                            raw = f"{state.symbol}|{state.timeframe}|{swing.swing_id}|{bar.timestamp.isoformat()}|{direction.value}"
                            signals.append(
                                StaleBreakoutSignal(
                                    signal_id=sha256(raw.encode("utf-8")).hexdigest()[:24],
                                    swing_id=swing.swing_id,
                                    direction=direction,
                                    entry_index=index,
                                    entered_at=bar.timestamp,
                                    swing_confirmed_at=swing.confirmed_at,
                                    level_price=level,
                                    age_hours=round(age_hours, 4),
                                    entry_mid=entry_mid,
                                    stop_price=stop,
                                    target_price=target,
                                )
                            )
                break
        return sorted(signals, key=lambda item: (item.entered_at, item.signal_id))

    def simulate(
        self,
        candles: Sequence[Candle],
        signals: Sequence[StaleBreakoutSignal],
        contract: ContractSpec,
    ) -> list[StaleBreakoutTrade]:
        ordered = tuple(candles)
        if not ordered:
            return []
        slip = self.config.slippage_points * contract.point
        commission = self.config.volume * self.config.commission_per_lot_round_trip
        trades: list[StaleBreakoutTrade] = []
        avail_index = -1

        for signal in sorted(signals, key=lambda item: (item.entry_index, item.signal_id)):
            idx = signal.entry_index
            if idx <= avail_index or idx + 1 >= len(ordered):
                continue
            entry_spread = max(0.0, ordered[idx].spread) * contract.point
            direction = signal.direction
            entry_price = signal.entry_mid + (
                entry_spread / 2 + slip if direction is TradeDirection.LONG else -(entry_spread / 2 + slip)
            )
            invalid_geometry = (
                direction is TradeDirection.LONG and not (signal.stop_price < entry_price < signal.target_price)
            ) or (
                direction is TradeDirection.SHORT and not (signal.target_price < entry_price < signal.stop_price)
            )
            if invalid_geometry:
                trades.append(
                    StaleBreakoutTrade(
                        signal.signal_id, direction, signal.entered_at, None, entry_price, None,
                        signal.stop_price, signal.target_price, 0.0, 0.0, 0.0, 0.0, None, "REJECTED_GEOMETRY",
                    )
                )
                continue
            risk_cash = abs(entry_price - signal.stop_price) * contract.contract_size * self.config.volume
            if risk_cash <= 0:
                continue

            closed_trade = None
            end_index = min(len(ordered), idx + 1 + self.config.max_hold_bars)
            for k in range(idx + 1, end_index):
                bar = ordered[k]
                target_hit = bar.high >= signal.target_price if direction is TradeDirection.LONG else bar.low <= signal.target_price
                stop_hit = bar.low <= signal.stop_price if direction is TradeDirection.LONG else bar.high >= signal.stop_price
                if target_hit and stop_hit:
                    closed_trade = StaleBreakoutTrade(
                        signal.signal_id, direction, signal.entered_at, bar.timestamp, entry_price, None,
                        signal.stop_price, signal.target_price, 0.0, 0.0, 0.0, 0.0, None, "AMBIGUOUS", True,
                    )
                    avail_index = k
                    break
                if target_hit or stop_hit:
                    raw_exit = signal.target_price if target_hit else signal.stop_price
                    exit_spread = max(0.0, bar.spread) * contract.point
                    exit_cost = exit_spread / 2 + slip
                    exit_price = raw_exit - exit_cost if direction is TradeDirection.LONG else raw_exit + exit_cost
                    gross = (exit_price - entry_price) * contract.contract_size * self.config.volume
                    if direction is TradeDirection.SHORT:
                        gross *= -1
                    swap = self.rollover_swap_dollars(signal.entered_at, bar.timestamp, direction, contract)
                    gross = round(gross, 10)
                    swap = round(swap, 10)
                    net = round(gross - commission + swap, 10)
                    r_mult = round(net / risk_cash, 8)
                    closed_trade = StaleBreakoutTrade(
                        signal.signal_id, direction, signal.entered_at, bar.timestamp, entry_price, exit_price,
                        signal.stop_price, signal.target_price, gross, commission, swap, net, r_mult,
                        "TARGET" if target_hit else "STOP",
                    )
                    avail_index = k
                    break
            if closed_trade is not None:
                trades.append(closed_trade)
            else:
                trades.append(
                    StaleBreakoutTrade(
                        signal.signal_id, direction, signal.entered_at, None, entry_price, None,
                        signal.stop_price, signal.target_price, 0.0, 0.0, 0.0, 0.0, None, "OPEN",
                    )
                )
        return trades

    def rollover_swap_dollars(
        self,
        entered_at: datetime,
        exited_at: datetime,
        direction: TradeDirection,
        contract: ContractSpec,
    ) -> float:
        rate_pts = self.config.swap_long_points if direction is TradeDirection.LONG else self.config.swap_short_points
        cur = entered_at.astimezone(timezone.utc).date()
        end = exited_at.astimezone(timezone.utc).date()
        nights = 0
        while cur < end:
            nights += 3 if cur.weekday() == self.config.triple_swap_weekday else 1
            cur += timedelta(days=1)
        return nights * rate_pts * contract.point * contract.contract_size * self.config.volume
