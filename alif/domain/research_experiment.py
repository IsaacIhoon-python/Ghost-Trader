from dataclasses import dataclass
from datetime import datetime

from domain.enums import ResearchExperimentStatus


@dataclass(frozen=True, slots=True)
class ResearchExperiment:
    experiment_id: str
    version: str
    strategy_family: str
    description: str
    status: ResearchExperimentStatus
    created_at: datetime
