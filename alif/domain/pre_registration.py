"""Immutable protocol for a future-only research hypothesis."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class PreRegistration:
    hypothesis_id: str
    parent_experiment_id: str
    source_study_id: str
    config_hash: str
    config_payload: str
    evaluation_start_at: datetime
    min_oos_closed_trades: int
    min_oos_expectancy: float
    rationale: str
    created_at: datetime
