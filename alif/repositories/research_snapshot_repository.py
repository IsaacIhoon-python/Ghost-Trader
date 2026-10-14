from domain.research_snapshot import ResearchSnapshot


class ResearchSnapshotRepository:
    """Idempotent storage of observation-only validator snapshots."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def save(self, snapshot: ResearchSnapshot) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO research_snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(snapshot_id) DO UPDATE SET
                    data_fresh=excluded.data_fresh, data_gap_count=excluded.data_gap_count,
                    liquidity_level_count=excluded.liquidity_level_count, crt_setup_count=excluded.crt_setup_count,
                    event_count=excluded.event_count, oos_closed_trades=excluded.oos_closed_trades,
                    oos_expectancy=excluded.oos_expectancy, validation_passed=excluded.validation_passed,
                    captured_at=excluded.captured_at
                """,
                self._row(snapshot),
            )

    def latest(self, symbol: str, timeframe: str) -> ResearchSnapshot | None:
        row = self.connection.execute(
            """SELECT * FROM research_snapshots WHERE symbol = ? AND timeframe = ?
               ORDER BY as_of DESC, snapshot_id DESC LIMIT 1""",
            (symbol, timeframe),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def latest_before(self, snapshot: ResearchSnapshot) -> ResearchSnapshot | None:
        row = self.connection.execute(
            """SELECT * FROM research_snapshots
               WHERE symbol = ? AND timeframe = ? AND as_of < ?
               ORDER BY as_of DESC, snapshot_id DESC LIMIT 1""",
            (snapshot.symbol, snapshot.timeframe, snapshot.as_of.isoformat()),
        ).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _row(snapshot: ResearchSnapshot) -> tuple:
        return (
            snapshot.snapshot_id, snapshot.symbol, snapshot.timeframe, snapshot.as_of.isoformat(),
            snapshot.input_started_at.isoformat(), snapshot.input_candle_count, int(snapshot.data_fresh),
            snapshot.data_gap_count, snapshot.liquidity_level_count, snapshot.crt_setup_count, snapshot.event_count,
            snapshot.oos_closed_trades, snapshot.oos_expectancy,
            None if snapshot.validation_passed is None else int(snapshot.validation_passed), snapshot.captured_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> ResearchSnapshot:
        parse = __import__("datetime").datetime.fromisoformat
        return ResearchSnapshot(
            row["snapshot_id"], row["symbol"], row["timeframe"], parse(row["as_of"]),
            parse(row["input_started_at"]), row["input_candle_count"], bool(row["data_fresh"]),
            row["data_gap_count"], row["liquidity_level_count"], row["crt_setup_count"], row["event_count"],
            row["oos_closed_trades"], row["oos_expectancy"],
            None if row["validation_passed"] is None else bool(row["validation_passed"]), parse(row["captured_at"]),
        )
