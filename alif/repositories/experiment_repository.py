"""Persistent lock records for forward-only research experiments."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json


@dataclass(frozen=True, slots=True)
class ExperimentLock:
    experiment_id: str
    config_hash: str
    oos_start_at: datetime


class ExperimentRepository:
    def __init__(self, connection) -> None:
        self.connection = connection

    def lock_or_get(self, experiment_id: str, payload: dict, oos_start_at: datetime) -> ExperimentLock:
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        config_hash = sha256(serialized.encode("utf-8")).hexdigest()
        row = self.connection.execute(
            "SELECT experiment_id, config_hash, oos_start_at FROM experiment_locks WHERE experiment_id = ?",
            (experiment_id,),
        ).fetchone()
        if row is not None:
            if row["config_hash"] != config_hash:
                raise ValueError(
                    f"Experiment '{experiment_id}' is locked with different settings. "
                    "Create a new experiment_id; do not reuse its forward sample."
                )
            return ExperimentLock(
                row["experiment_id"], row["config_hash"], datetime.fromisoformat(row["oos_start_at"])
            )

        locked_at = oos_start_at.astimezone(timezone.utc)
        self.connection.execute(
            "INSERT INTO experiment_locks (experiment_id, config_hash, oos_start_at) VALUES (?, ?, ?)",
            (experiment_id, config_hash, locked_at.isoformat()),
        )
        self.connection.commit()
        return ExperimentLock(experiment_id, config_hash, locked_at)
