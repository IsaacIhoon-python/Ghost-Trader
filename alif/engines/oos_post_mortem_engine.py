"""Descriptive analysis of the already-locked forward-OOS paper trades."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime, timezone
from hashlib import sha256

from domain.candle import Candle
from domain.enums import VolatilityState
from domain.liquidity import LiquidityLevel
from domain.liquidity_event import LiquidityEvent
from domain.post_mortem import PostMortemBucket, PostMortemStudy
from domain.trade import SimulatedTrade
from engines.atr_engine import ATREngine
from engines.timezone_aware_session_engine import TimezoneAwareSessionEngine


class OOSPostMortemEngine:
    """Explain a frozen OOS result without proposing or filtering a new strategy."""

    _DIMENSIONS = ("SESSION", "VOLATILITY", "LIQUIDITY_TYPE", "EXIT")

    def __init__(self, atr_period: int = 14) -> None:
        if atr_period < 1:
            raise ValueError("ATR period must be positive.")
        self.atr_period = atr_period
        self._atr_engine = ATREngine()
        self._session_engine = TimezoneAwareSessionEngine()

    def analyze(
        self,
        *,
        experiment_id: str,
        config_hash: str,
        oos_start_at: datetime,
        candles: Sequence[Candle],
        trades: Sequence[SimulatedTrade],
        events: Sequence[LiquidityEvent],
        levels: Sequence[LiquidityLevel],
        captured_at: datetime | None = None,
    ) -> PostMortemStudy:
        ordered = tuple(candles)
        if not ordered:
            raise ValueError("Post-mortem analysis requires completed candles.")
        cutoff = oos_start_at.astimezone(timezone.utc)
        captured = (captured_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        event_by_id = {event.event_id: event for event in events}
        level_by_id = {level.liquidity_id: level for level in levels}
        candle_index = {candle.timestamp: index for index, candle in enumerate(ordered)}
        atr_values = self._atr_engine.wilder_values(list(ordered), self.atr_period)
        closed = [
            trade
            for trade in trades
            if trade.entered_at >= cutoff and trade.exit_price is not None and not trade.ambiguous
        ]

        grouped: dict[tuple[str, str], list[SimulatedTrade]] = defaultdict(list)
        for trade in closed:
            event = event_by_id.get(trade.event_id)
            if event is None:
                continue
            index = candle_index.get(trade.entered_at)
            atr = None if index is None else atr_values[index]
            level = level_by_id.get(event.liquidity_id)
            grouped[("SESSION", self._session_engine.determine_session(trade.entered_at).value)].append(trade)
            grouped[("VOLATILITY", self._volatility_label(atr))].append(trade)
            grouped[("LIQUIDITY_TYPE", self._liquidity_label(level))].append(trade)
            grouped[("EXIT", trade.outcome)].append(trade)

        buckets = tuple(
            self._bucket(dimension, label, members)
            for dimension in self._DIMENSIONS
            for (bucket_dimension, label), members in sorted(grouped.items())
            if bucket_dimension == dimension
        )
        net_pnl = round(float(sum(trade.net_pnl for trade in closed)), 10)
        raw = "|".join(
            (experiment_id, config_hash, ordered[-1].timestamp.isoformat(), str(len(ordered)), str(len(closed)))
        )
        return PostMortemStudy(
            study_id=sha256(raw.encode("utf-8")).hexdigest()[:24],
            experiment_id=experiment_id,
            config_hash=config_hash,
            as_of=ordered[-1].timestamp,
            oos_start_at=cutoff,
            input_candle_count=len(ordered),
            closed_trades=len(closed),
            net_pnl=net_pnl,
            expectancy=None if not closed else round(net_pnl / len(closed), 10),
            buckets=buckets,
            captured_at=captured,
        )

    @staticmethod
    def _liquidity_label(level: LiquidityLevel | None) -> str:
        return "UNKNOWN" if level is None else level.liquidity_type.value

    @staticmethod
    def _volatility_label(atr: float | None) -> str:
        if atr is None:
            return "UNAVAILABLE"
        if atr < 2:
            return VolatilityState.LOW.value
        if atr < 5:
            return VolatilityState.NORMAL.value
        if atr < 10:
            return VolatilityState.HIGH.value
        return VolatilityState.EXTREME.value

    @staticmethod
    def _bucket(dimension: str, label: str, trades: Sequence[SimulatedTrade]) -> PostMortemBucket:
        wins = int(sum(trade.net_pnl > 0 for trade in trades))
        losses = int(sum(trade.net_pnl < 0 for trade in trades))
        net_pnl = round(float(sum(trade.net_pnl for trade in trades)), 10)
        durations = [
            (trade.exited_at - trade.entered_at).total_seconds() / 60
            for trade in trades
            if trade.exited_at is not None
        ]
        return PostMortemBucket(
            dimension=dimension,
            label=label,
            closed_trades=len(trades),
            wins=wins,
            losses=losses,
            net_pnl=net_pnl,
            expectancy=round(net_pnl / len(trades), 10),
            average_hold_minutes=round(sum(durations) / len(durations), 4) if durations else 0.0,
        )
