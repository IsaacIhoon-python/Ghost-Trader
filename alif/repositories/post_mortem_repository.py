"""Idempotent SQLite storage for descriptive OOS post-mortem evidence."""

import json
from datetime import datetime

from domain.post_mortem import PostMortemBucket, PostMortemStudy


class PostMortemRepository:
    def __init__(self, connection) -> None:
        self.connection = connection

    def save(self, study: PostMortemStudy) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO oos_post_mortem_studies VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(study_id) DO UPDATE SET
                    net_pnl=excluded.net_pnl, expectancy=excluded.expectancy,
                    buckets_json=excluded.buckets_json, captured_at=excluded.captured_at
                """,
                self._row(study),
            )

    def latest(self, experiment_id: str) -> PostMortemStudy | None:
        row = self.connection.execute(
            """SELECT * FROM oos_post_mortem_studies WHERE experiment_id = ?
               ORDER BY as_of DESC, study_id DESC LIMIT 1""",
            (experiment_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _row(study: PostMortemStudy) -> tuple:
        return (
            study.study_id, study.experiment_id, study.config_hash, study.as_of.isoformat(),
            study.oos_start_at.isoformat(), study.input_candle_count, study.closed_trades,
            study.net_pnl, study.expectancy,
            json.dumps([{
                "dimension": bucket.dimension, "label": bucket.label,
                "closed_trades": bucket.closed_trades, "wins": bucket.wins, "losses": bucket.losses,
                "net_pnl": bucket.net_pnl, "expectancy": bucket.expectancy,
                "average_hold_minutes": bucket.average_hold_minutes,
            } for bucket in study.buckets], sort_keys=True),
            study.captured_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> PostMortemStudy:
        payload = json.loads(row["buckets_json"])
        return PostMortemStudy(
            study_id=row["study_id"], experiment_id=row["experiment_id"], config_hash=row["config_hash"],
            as_of=datetime.fromisoformat(row["as_of"]), oos_start_at=datetime.fromisoformat(row["oos_start_at"]),
            input_candle_count=row["input_candle_count"], closed_trades=row["closed_trades"],
            net_pnl=row["net_pnl"], expectancy=row["expectancy"],
            buckets=tuple(PostMortemBucket(**item) for item in payload),
            captured_at=datetime.fromisoformat(row["captured_at"]),
        )
