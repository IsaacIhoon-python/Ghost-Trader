from dataclasses import dataclass
from math import exp

from domain.liquidity import LiquidityLevel
from domain.liquidity_event import LiquidityEvent
from engines.liquidity_engine import LiquidityConfig
from engines.timezone_aware_session_engine import TimezoneAwareSessionEngine


@dataclass(frozen=True, slots=True)
class SignalSelectionConfig:
    min_liquidity_score: float = 0.0
    require_structure: bool = False
    allowed_sessions: tuple[str, ...] = ()
    allowed_liquidity_types: tuple[str, ...] = ()


def select_independent_events(
    events: list[LiquidityEvent],
    levels: tuple[LiquidityLevel, ...],
    config: SignalSelectionConfig,
    liquidity_config: LiquidityConfig | None = None,
) -> list[LiquidityEvent]:
    """Keep one level per signal timestamp without using future score inputs.

    A report's ranked score is evaluated at its final ``as_of`` timestamp and
    must never filter a historical signal.  In causal mode, only intrinsic
    strength and freshness known when the event occurred are used.  Cluster
    contribution is deliberately zero until a rolling cluster snapshot exists.
    """
    levels_by_id = {level.liquidity_id: level for level in levels}
    session_engine = TimezoneAwareSessionEngine()
    selected: dict[tuple, LiquidityEvent] = {}
    for event in events:
        level = levels_by_id.get(event.liquidity_id)
        score = (
            _causal_score(level, event.first_known_at, liquidity_config)
            if liquidity_config is not None and level is not None
            else (0.0 if level is None else level.liquidity_score)
        )
        if score < config.min_liquidity_score:
            continue
        if config.allowed_liquidity_types and (level is None or level.liquidity_type.value not in config.allowed_liquidity_types):
            continue
        if config.require_structure and (
            event.structure_at is None or event.first_known_at != event.structure_at
        ):
            continue
        if config.allowed_sessions and session_engine.determine_session(event.first_known_at).value not in config.allowed_sessions:
            continue
        key = (event.direction, event.first_known_at)
        current = selected.get(key)
        if current is None:
            selected[key] = event
            continue
        current_score = (
            _causal_score(levels_by_id[current.liquidity_id], current.first_known_at, liquidity_config)
            if liquidity_config is not None and current.liquidity_id in levels_by_id
            else (levels_by_id.get(current.liquidity_id).liquidity_score if current.liquidity_id in levels_by_id else 0.0)
        )
        if current is None or (score, event.event_id) > (
            current_score, current.event_id
        ):
            selected[key] = event
    return sorted(selected.values(), key=lambda event: (event.first_known_at, event.event_id))


def _causal_score(level: LiquidityLevel, as_of, config: LiquidityConfig) -> float:
    age_seconds = max(0.0, (as_of - level.knowable_at).total_seconds())
    freshness = exp(-age_seconds / (config.freshness_half_life_hours * 3600.0))
    strength = min(max(level.strength, 0.0) / config.strength_cap, 1.0)
    return round(config.strength_weight * strength + config.freshness_weight * freshness, 8)
