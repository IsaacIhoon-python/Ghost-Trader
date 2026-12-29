from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

from domain.enums import EventOutcomeStatus, PathType, TradeDirection
from domain.liquidity import LiquidityLevel
from domain.liquidity_event import LiquidityEvent
from domain.market_state import MarketState
from engines.structure_engine import StructureEngine
from engines.atr_engine import ATREngine


@dataclass(frozen=True, slots=True)
class EventStudyConfig:
    outcome_bars: int = 60
    stop_buffer_atr: float = 0.10
    target_r_multiple: float = 1.0
    displacement_atr: float = 0.75
    immediate_bars: int = 3
    entry_requires_structure: bool = False
    atr_period: int = 14

    def __post_init__(self) -> None:
        if self.outcome_bars < 1 or self.target_r_multiple <= 0:
            raise ValueError("Event-study horizon and target multiple must be positive.")
        if self.atr_period < 1:
            raise ValueError("ATR period must be positive.")


class EventStudyEngine:
    """Chronological, fixed-horizon event measurement for liquidity interactions."""

    def __init__(self, config: EventStudyConfig | None = None) -> None:
        self.config = config or EventStudyConfig()
        self.structure = StructureEngine()
        self.atr_engine = ATREngine()

    def analyze(self, state: MarketState, levels: tuple[LiquidityLevel, ...]) -> list[LiquidityEvent]:
        candles = state.candles
        atr_values = self.atr_engine.wilder_values(list(candles), self.config.atr_period)
        timestamps = [candle.timestamp for candle in candles]
        events = []
        for level in levels:
            event = self._event_for_level(state, level, atr_values, timestamps)
            if event is not None:
                events.append(event)
        return events

    def _event_for_level(
        self,
        state: MarketState,
        level: LiquidityLevel,
        atr_values,
        timestamps: list,
    ) -> LiquidityEvent | None:
        candles = state.candles
        start = bisect_right(timestamps, level.knowable_at)
        if start >= len(candles):
            return None
        direction = TradeDirection.LONG if level.side == "LOW" else TradeDirection.SHORT
        price = level.price
        touched_at = taken_at = None
        if direction is TradeDirection.LONG:
            for index in range(start, len(candles)):
                candle = candles[index]
                if touched_at is None and candle.low <= price <= candle.high:
                    touched_at = candle.timestamp
                if candle.low < price:
                    taken_at = taken_at or candle.timestamp
                    if candle.close > price:
                        return self._measure_sweep(
                            state, level, direction, touched_at or candle.timestamp, taken_at, index, atr_values
                        )
        else:
            for index in range(start, len(candles)):
                candle = candles[index]
                if touched_at is None and candle.low <= price <= candle.high:
                    touched_at = candle.timestamp
                if candle.high > price:
                    taken_at = taken_at or candle.timestamp
                    if candle.close < price:
                        return self._measure_sweep(
                            state, level, direction, touched_at or candle.timestamp, taken_at, index, atr_values
                        )
        return None

    def _measure_sweep(self, state, level, direction, touched_at, taken_at, sweep_index, atr_values):
        sweep = state.candles[sweep_index]
        structure_search_end = min(len(state.candles) - 1, sweep_index + self.config.outcome_bars)
        sweep_atr = atr_values[sweep_index]
        if sweep_atr is None:
            return None
        structure = self.structure.first_break_after(
            state.candles,
            sweep_index,
            direction,
            sweep_atr,
            self.config.displacement_atr,
            end_index=structure_search_end,
        )
        # A structure-confirmed strategy cannot enter at the earlier sweep.
        if self.config.entry_requires_structure:
            if structure is None:
                return None
            entry_index = structure.source_index
            entry = structure.price
            first_known_at = structure.confirmed_at
        else:
            entry_index = sweep_index
            entry = sweep.close
            first_known_at = sweep.timestamp
        entry_atr = atr_values[entry_index]
        if entry_atr is None:
            return None
        buffer = entry_atr * self.config.stop_buffer_atr
        stop = sweep.low - buffer if direction is TradeDirection.LONG else sweep.high + buffer
        # Directional risk must be strictly positive; otherwise a delayed BOS
        # entry has already closed past the sweep invalidation level.
        risk = (entry - stop) if direction is TradeDirection.LONG else (stop - entry)
        if risk <= 0:
            return None
        target = entry + risk * self.config.target_r_multiple if direction is TradeDirection.LONG else entry - risk * self.config.target_r_multiple
        end_index = min(len(state.candles) - 1, entry_index + self.config.outcome_bars)
        window = state.candles[entry_index + 1 : end_index + 1]
        if not window:
            return None
        outcome, target_at, invalidated_at, path, terminal_offset = self._outcome(
            window, direction, entry, stop, target
        )
        mfe, mae = self._excursions(window[:terminal_offset], direction, entry)
        raw = f"{level.liquidity_id}|{first_known_at.isoformat()}|{direction.value}"
        return LiquidityEvent(
            event_id=sha256(raw.encode()).hexdigest()[:24],
            liquidity_id=level.liquidity_id,
            symbol=state.symbol,
            timeframe=state.timeframe,
            direction=direction,
            touched_at=touched_at,
            taken_at=taken_at,
            swept_at=sweep.timestamp,
            first_known_at=first_known_at,
            entry_price=entry,
            stop_price=stop,
            target_price=target,
            structure_at=None if structure is None else structure.confirmed_at,
            structure_type=None if structure is None else structure.structure_type,
            outcome_status=outcome,
            observed_until=state.candles[end_index].timestamp,
            mfe=mfe,
            mae=mae,
            time_to_target_seconds=None if target_at is None else (target_at - first_known_at).total_seconds(),
            time_to_invalidation_seconds=None if invalidated_at is None else (invalidated_at - first_known_at).total_seconds(),
            path_type=path,
        )

    def _outcome(self, candles, direction, entry, stop, target):
        for offset, candle in enumerate(candles, start=1):
            target_hit = candle.high >= target if direction is TradeDirection.LONG else candle.low <= target
            stop_hit = candle.low <= stop if direction is TradeDirection.LONG else candle.high >= stop
            if target_hit and stop_hit:
                return EventOutcomeStatus.AMBIGUOUS, candle.timestamp, candle.timestamp, None, offset
            if target_hit:
                path = PathType.IMMEDIATE_EXPANSION if offset <= self.config.immediate_bars else PathType.RETRACE_THEN_EXPAND
                return EventOutcomeStatus.TARGET, candle.timestamp, None, path, offset
            if stop_hit:
                return EventOutcomeStatus.INVALIDATED, None, candle.timestamp, PathType.FAILED_MSS, offset
        return EventOutcomeStatus.OPEN, None, None, None, len(candles)

    @staticmethod
    def _excursions(candles, direction, entry):
        if direction is TradeDirection.LONG:
            return max(0.0, max(candle.high - entry for candle in candles)), max(0.0, max(entry - candle.low for candle in candles))
        return max(0.0, max(entry - candle.low for candle in candles)), max(0.0, max(candle.high - entry for candle in candles))


def outcome_counts(events: list[LiquidityEvent]) -> dict[str, int]:
    return dict(Counter(event.outcome_status.value for event in events))
