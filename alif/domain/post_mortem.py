"""Immutable, descriptive results for a failed forward-OOS study."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class PostMortemBucket:
    dimension: str
    label: str
    closed_trades: int
    wins: int
    losses: int
    net_pnl: float
    expectancy: float
    average_hold_minutes: float


@dataclass(frozen=True, slots=True)
class PostMortemStudy:
    study_id: str
    experiment_id: str
    config_hash: str
    as_of: datetime
    oos_start_at: datetime
    input_candle_count: int
    closed_trades: int
    net_pnl: float
    expectancy: float | None
    buckets: tuple[PostMortemBucket, ...]
    captured_at: datetime
