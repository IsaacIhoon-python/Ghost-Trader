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
        daily_tz = ZoneInfo(self.config.daily_timezone)
        london_tz = ZoneInfo(self.config.london_timezone)
        daily_groups: dict[object, list] = {}
        london_groups: dict[object, list] = {}
        for candle in state.candles:
            daily_groups.setdefault(candle.timestamp.astimezone(daily_tz).date(), []).append(candle)
            london_local = candle.timestamp.astimezone(london_tz)
            if london_local.hour == self.config.london_reference_hour:
                london_groups.setdefault(london_local.date(), []).append(candle)

        sorted_days = sorted(daily_groups)
        if len(sorted_days) < 2:
            return []

        setups: list[CRTSetup] = []
        for prev_day, current_day in zip(sorted_days, sorted_days[1:]):
            prev_candles = daily_groups[prev_day]
            daily_range = PriceRange(
                prev_candles[0].timestamp,
                prev_candles[-1].timestamp,
                max(c.high for c in prev_candles),
                min(c.low for c in prev_candles),
            )
            london_candles = london_groups.get(current_day)
            if not london_candles or london_candles[-1].timestamp >= state.as_of:
                continue
            london_range = PriceRange(
                london_candles[0].timestamp,
                london_candles[-1].timestamp,
                max(c.high for c in london_candles),
                min(c.low for c in london_candles),
            )
            day_candles = tuple(daily_groups[current_day])
            for sweep in self.sweeps.find_crt_sweeps(
                day_candles,
                daily_range,
                london_range,
                self.config.new_york_timezone,
                self.config.ny_manipulation_start_hour,
                self.config.ny_manipulation_end_hour,
            ):
                sweep_atr = state.causal_atr_at(sweep.swept_at)
                if sweep_atr is None or sweep_atr <= 0:
                    continue
                structure = self.structure.first_break_after(
                    day_candles,
                    sweep.source_index,
                    sweep.direction,
                    sweep_atr,
                    self.config.displacement_atr,
                )
                if structure is None:
                    continue
                fvg = self.fvgs.at(day_candles, structure.source_index)
                if fvg is None or fvg.direction is not sweep.direction:
                    continue
                structure_global_index = next(
                    (i for i, c in enumerate(state.candles) if c.timestamp == structure.confirmed_at),
                    None,
                )
                if structure_global_index is None:
                    continue
                setup = self._build_setup(
                    state, daily_range, london_range, sweep, structure, structure_global_index, fvg
                )
                if setup is not None:
                    setups.append(setup)
        return setups

    def _build_setup(self, state, daily_range, london_range, sweep, structure, structure_global_index, fvg) -> CRTSetup | None:
        entry = (fvg.lower + fvg.upper) / 2
        structure_atr = state.causal_atr_at(structure.confirmed_at)
        if structure_atr is None or structure_atr <= 0:
            return None
        buffer = structure_atr * self.config.stop_buffer_atr
        if sweep.direction is TradeDirection.LONG:
            stop, target = sweep.price - buffer, daily_range.high
            invalidated = self._first_invalidating_candle(state, structure_global_index, stop, TradeDirection.LONG)
        else:
            stop, target = sweep.price + buffer, daily_range.low
            invalidated = self._first_invalidating_candle(state, structure_global_index, stop, TradeDirection.SHORT)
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
