import json
from datetime import datetime

from domain.pattern_observation import PatternCell, PatternObservationSnapshot


class PatternObservationRepository:
    """SQLite storage for descriptive observer snapshots, separate from OOS data."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def save(self, snapshot: PatternObservationSnapshot) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO pattern_observation_snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(snapshot_id) DO UPDATE SET
                    data_fresh=excluded.data_fresh, data_gap_count=excluded.data_gap_count,
                    cells_json=excluded.cells_json, captured_at=excluded.captured_at
                """,
                self._row(snapshot),
            )

    def latest(self, symbol: str, timeframe: str) -> PatternObservationSnapshot | None:
        row = self.connection.execute(
            """SELECT * FROM pattern_observation_snapshots WHERE symbol = ? AND timeframe = ?
               ORDER BY as_of DESC, snapshot_id DESC LIMIT 1""",
            (symbol, timeframe),
        ).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _row(snapshot: PatternObservationSnapshot) -> tuple:
        return (
            snapshot.snapshot_id,
            snapshot.symbol,
            snapshot.timeframe,
            snapshot.as_of.isoformat(),
            snapshot.input_started_at.isoformat(),
            snapshot.input_candle_count,
            int(snapshot.data_fresh),
            snapshot.data_gap_count,
            json.dumps([cell.__dict__ if hasattr(cell, "__dict__") else {
                "utc_session": cell.utc_session,
                "weekday": cell.weekday,
                "volatility_state": cell.volatility_state,
                "observations": cell.observations,
                "bullish_count": cell.bullish_count,
                "bearish_count": cell.bearish_count,
                "flat_count": cell.flat_count,
                "directional_balance": cell.directional_balance,
                "mean_normalized_range": cell.mean_normalized_range,
                "mean_normalized_body": cell.mean_normalized_body,
            } for cell in snapshot.cells], sort_keys=True),
            snapshot.captured_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> PatternObservationSnapshot:
        cells = tuple(PatternCell(**item) for item in json.loads(row["cells_json"]))
        return PatternObservationSnapshot(
            snapshot_id=row["snapshot_id"],
            symbol=row["symbol"],
            timeframe=row["timeframe"],
            as_of=datetime.fromisoformat(row["as_of"]),
            input_started_at=datetime.fromisoformat(row["input_started_at"]),
            input_candle_count=row["input_candle_count"],
            data_fresh=bool(row["data_fresh"]),
            data_gap_count=row["data_gap_count"],
            cells=cells,
            captured_at=datetime.fromisoformat(row["captured_at"]),
        )
