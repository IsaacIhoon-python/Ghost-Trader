from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class CandleArchiveCoverage:
    symbol: str
    timeframe: str
    candle_count: int
    first_completed_at: datetime
    latest_completed_at: datetime
    revision_count: int


@dataclass(frozen=True, slots=True)
class CandleArchiveIngest:
    received_count: int
    inserted_count: int
    already_archived_count: int
    revision_count: int
