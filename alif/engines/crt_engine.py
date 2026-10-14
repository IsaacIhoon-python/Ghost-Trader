from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

from domain.crt import CRTSetup, PriceRange
from domain.enums import CRTSetupStatus, TradeDirection
from domain.market_state import MarketState
from engines.fvg_engine import FVGEngine
from engines.structure_engine import StructureEngine
from engines.sweep_engine import SweepEngine


@dataclass(frozen=True, slots=True)
class CRTConfig:
    daily_timezone: str = "America/New_York"
    london_timezone: str = "Europe/London"
    new_york_timezone: str = "America/New_York"
    london_reference_hour: int = 8
    ny_manipulation_start_hour: int = 8
    ny_manipulation_end_hour: int = 11
    displacement_atr: float = 0.75
    stop_buffer_atr: float = 0.10
    expiry_bars: int = 24
    bar_minutes: int = 5


class CRTEngine:
    """Causal CRT setup detection. It deliberately emits no executable orders."""

    def __init__(self, config: CRTConfig | None = None) -> None:
        self.config = config or CRTConfig()
        self.sweeps = SweepEngine()
        self.structure = StructureEngine()
        self.fvgs = FVGEngine()

    def detect(self, state: MarketState) -> list[CRTSetup]:
        daily_range = self._previous_completed_daily_range(state)
        london_range = self._last_completed_london_range(state)
        if daily_range is None or london_range is None:
            return []

        setups: list[CRTSetup] = []
        for sweep in self.sweeps.find_crt_sweeps(
            state.candles,
            daily_range,
            london_range,
            self.config.new_york_timezone,
            self.config.ny_manipulation_start_hour,
            self.config.ny_manipulation_end_hour,
        ):
            structure = self.structure.first_break_after(
                state.candles,
                sweep.source_index,
                sweep.direction,
                state.atr.value,
                self.config.displacement_atr,
            )
            if structure is None:
                continue
            fvg = self.fvgs.at(state.candles, structure.source_index)
            if fvg is None or fvg.direction is not sweep.direction:
                continue
            setup = self._build_setup(state, daily_range, london_range, sweep, structure, fvg)
            if setup is not None:
                setups.append(setup)
        return setups

    def _previous_completed_daily_range(self, state: MarketState) -> PriceRange | None:
        timezone = ZoneInfo(self.config.daily_timezone)
        groups: dict[object, list] = {}
        for candle in state.candles:
            groups.setdefault(candle.timestamp.astimezone(timezone).date(), []).append(candle)
        completed_dates = sorted(groups)[:-1]
        if not completed_dates:
            return None
        candles = groups[completed_dates[-1]]
        return PriceRange(candles[0].timestamp, candles[-1].timestamp, max(c.high for c in candles), min(c.low for c in candles))

    def _last_completed_london_range(self, state: MarketState) -> PriceRange | None:
        timezone = ZoneInfo(self.config.london_timezone)
        groups: dict[tuple[object, int], list] = {}
        for candle in state.candles:
            local = candle.timestamp.astimezone(timezone)
            if local.hour == self.config.london_reference_hour:
                groups.setdefault((local.date(), local.hour), []).append(candle)
        candidates = [candles for candles in groups.values() if candles[-1].timestamp < state.as_of]
        if not candidates:
            return None
        candles = max(candidates, key=lambda items: items[-1].timestamp)
        return PriceRange(candles[0].timestamp, candles[-1].timestamp, max(c.high for c in candles), min(c.low for c in candles))

    def _build_setup(self, state, daily_range, london_range, sweep, structure, fvg) -> CRTSetup | None:
        entry = (fvg.lower + fvg.upper) / 2
        buffer = state.atr.value * self.config.stop_buffer_atr
        if sweep.direction is TradeDirection.LONG:
            stop, target = sweep.price - buffer, daily_range.high
            invalidated = self._first_invalidating_candle(state, structure.source_index, stop, TradeDirection.LONG)
        else:
            stop, target = sweep.price + buffer, daily_range.low
            invalidated = self._first_invalidating_candle(state, structure.source_index, stop, TradeDirection.SHORT)
        if (sweep.direction is TradeDirection.LONG and not stop < entry < target) or (
            sweep.direction is TradeDirection.SHORT and not target < entry < stop
        ):
            return None

        expires_at = structure.confirmed_at + timedelta(minutes=self.config.bar_minutes * self.config.expiry_bars)
        if invalidated is not None:
            status = CRTSetupStatus.INVALIDATED
        elif state.as_of > expires_at:
            status = CRTSetupStatus.EXPIRED
        else:
            status = CRTSetupStatus.READY
        raw = "|".join(
            (state.symbol, state.timeframe, sweep.direction.value, sweep.swept_at.isoformat(), structure.confirmed_at.isoformat())
        )
        return CRTSetup(
            setup_id=sha256(raw.encode()).hexdigest()[:24],
            symbol=state.symbol,
            timeframe=state.timeframe,
            direction=sweep.direction,
            status=status,
            daily_range=daily_range,
            london_range=london_range,
            sweep_at=sweep.swept_at,
            sweep_price=sweep.price,
            structure_at=structure.confirmed_at,
            structure_type=structure.structure_type,
            fvg_lower=fvg.lower,
            fvg_upper=fvg.upper,
            entry_price=entry,
            stop_loss=stop,
            target_price=target,
            detected_at=structure.confirmed_at,
            expires_at=expires_at,
            invalidated_at=None if invalidated is None else invalidated.timestamp,
        )

    @staticmethod
    def _first_invalidating_candle(state, start_index, stop, direction):
        for candle in state.candles[start_index + 1 :]:
            if direction is TradeDirection.LONG and candle.low <= stop:
                return candle
            if direction is TradeDirection.SHORT and candle.high >= stop:
                return candle
        return None
