"""SQLite lock for separately pre-registered research hypotheses."""

from datetime import datetime

from domain.pre_registration import PreRegistration


class PreRegistrationRepository:
    def __init__(self, connection) -> None:
        self.connection = connection

    def lock_or_get(self, registration: PreRegistration) -> PreRegistration:
        row = self.connection.execute(
            "SELECT * FROM research_pre_registrations WHERE hypothesis_id = ?",
            (registration.hypothesis_id,),
        ).fetchone()
        if row is None:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO research_pre_registrations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    self._row(registration),
                )
            return registration
        saved = self._from_row(row)
        if (
            saved.config_hash != registration.config_hash
            or saved.evaluation_start_at != registration.evaluation_start_at
            or saved.source_study_id != registration.source_study_id
        ):
            raise ValueError(
                f"Hypothesis '{registration.hypothesis_id}' is already pre-registered with a different protocol."
            )
        return saved

    def get(self, hypothesis_id: str) -> PreRegistration | None:
        row = self.connection.execute(
            "SELECT * FROM research_pre_registrations WHERE hypothesis_id = ?", (hypothesis_id,)
        ).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _row(value: PreRegistration) -> tuple:
        return (
            value.hypothesis_id, value.parent_experiment_id, value.source_study_id, value.config_hash,
            value.config_payload, value.evaluation_start_at.isoformat(), value.min_oos_closed_trades,
            value.min_oos_expectancy, value.rationale, value.created_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> PreRegistration:
        return PreRegistration(
            row["hypothesis_id"], row["parent_experiment_id"], row["source_study_id"], row["config_hash"],
            row["config_payload"], datetime.fromisoformat(row["evaluation_start_at"]),
            row["min_oos_closed_trades"], row["min_oos_expectancy"], row["rationale"],
            datetime.fromisoformat(row["created_at"]),
        )
