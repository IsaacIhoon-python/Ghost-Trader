from datetime import datetime

from domain.enums import ResearchExperimentStatus
from domain.research_experiment import ResearchExperiment


class ResearchExperimentRepository:
    """Registry for future research; it has no order-management capability."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def ensure_draft(self, experiment: ResearchExperiment) -> None:
        if experiment.status is not ResearchExperimentStatus.DRAFT:
            raise ValueError("Only disabled DRAFT experiments may be registered automatically.")
        with self.connection:
            self.connection.execute(
                """INSERT INTO research_experiments VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(experiment_id) DO NOTHING""",
                self._row(experiment),
            )

    def list_all(self) -> list[ResearchExperiment]:
        rows = self.connection.execute(
            "SELECT * FROM research_experiments ORDER BY created_at, experiment_id"
        ).fetchall()
        return [self._from_row(row) for row in rows]

    @staticmethod
    def _row(experiment: ResearchExperiment) -> tuple:
        return (
            experiment.experiment_id, experiment.version, experiment.strategy_family, experiment.description,
            experiment.status.value, experiment.created_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> ResearchExperiment:
        return ResearchExperiment(
            row["experiment_id"], row["version"], row["strategy_family"], row["description"],
            ResearchExperimentStatus(row["status"]), datetime.fromisoformat(row["created_at"]),
        )
