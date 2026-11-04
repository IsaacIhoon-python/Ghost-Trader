from datetime import datetime, timezone
from hashlib import sha256

from domain.candle import Candle
from domain.candle_archive import CandleArchiveCoverage, CandleArchiveIngest


class CandleArchiveRepository:
    """Immutable, idempotent local storage for completed broker candles.

    This is intentionally separate from the legacy ``candles`` table and from
    every validator table.  The first observed completed OHLC value is kept as
    the canonical research input; a later broker revision is audited instead
    of silently changing historical research data.
    """

    def __init__(self, connection) -> None:
        self.connection = connection

    def ingest(
        self,
        symbol: str,
        timeframe: str,
        candles: list[Candle],
        *,
        ingested_at: datetime | None = None,
    ) -> CandleArchiveIngest:
        if not candles:
            raise ValueError("At least one completed candle is required for archive ingest.")
        if any(left.timestamp >= right.timestamp for left, right in zip(candles, candles[1:])):
            raise ValueError("Archived candles must be strictly ordered by ascending UTC timestamp.")
        observed_at = (ingested_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        existing = {
            row["timestamp"]: row
            for row in self.connection.execute(
                """SELECT timestamp, open, high, low, close, volume, spread
                   FROM market_candle_archive
                   WHERE symbol = ? AND timeframe = ? AND timestamp BETWEEN ? AND ?""",
                (symbol, timeframe, candles[0].timestamp.isoformat(), candles[-1].timestamp.isoformat()),
            )
        }
        inserted = 0
        revisions = 0
        with self.connection:
            for candle in candles:
                timestamp = candle.timestamp.isoformat()
                row = existing.get(timestamp)
                if row is None:
                    self.connection.execute(
                        """INSERT INTO market_candle_archive
                           (symbol, timeframe, timestamp, open, high, low, close, volume, spread, first_seen_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        self._candle_row(symbol, timeframe, candle, observed_at),
                    )
                    inserted += 1
                elif self._different(row, candle):
                    revisions += self._record_revision(symbol, timeframe, row, candle, observed_at)
        return CandleArchiveIngest(len(candles), inserted, len(candles) - inserted, revisions)

    def candles(self, symbol: str, timeframe: str) -> list[Candle]:
        rows = self.connection.execute(
            """SELECT timestamp, open, high, low, close, volume, spread
               FROM market_candle_archive WHERE symbol = ? AND timeframe = ? ORDER BY timestamp""",
            (symbol, timeframe),
        ).fetchall()
        return [
            Candle(
                timestamp=datetime.fromisoformat(row["timestamp"]),
                open=row["open"], high=row["high"], low=row["low"], close=row["close"],
                volume=row["volume"], spread=row["spread"],
            )
            for row in rows
        ]

    def coverage(self, symbol: str, timeframe: str) -> CandleArchiveCoverage | None:
        row = self.connection.execute(
            """SELECT COUNT(*) AS candle_count, MIN(timestamp) AS first_completed_at,
                      MAX(timestamp) AS latest_completed_at
               FROM market_candle_archive WHERE symbol = ? AND timeframe = ?""",
            (symbol, timeframe),
        ).fetchone()
        if row["candle_count"] == 0:
            return None
        revisions = self.connection.execute(
            """SELECT COUNT(*) FROM market_candle_revisions WHERE symbol = ? AND timeframe = ?""",
            (symbol, timeframe),
        ).fetchone()[0]
        return CandleArchiveCoverage(
            symbol, timeframe, row["candle_count"], datetime.fromisoformat(row["first_completed_at"]),
            datetime.fromisoformat(row["latest_completed_at"]), revisions,
        )

    @staticmethod
    def _candle_row(symbol: str, timeframe: str, candle: Candle, seen_at: datetime) -> tuple:
        return (
            symbol, timeframe, candle.timestamp.isoformat(), candle.open, candle.high, candle.low,
            candle.close, candle.volume, candle.spread, seen_at.isoformat(),
        )

    @staticmethod
    def _different(row, candle: Candle) -> bool:
        return any((
            row["open"] != candle.open, row["high"] != candle.high, row["low"] != candle.low,
            row["close"] != candle.close, row["volume"] != candle.volume, row["spread"] != candle.spread,
        ))

    def _record_revision(self, symbol: str, timeframe: str, archived, observed: Candle, detected_at: datetime) -> int:
        raw = "|".join((symbol, timeframe, observed.timestamp.isoformat(), str(observed.open), str(observed.high),
                        str(observed.low), str(observed.close), str(observed.volume), str(observed.spread)))
        revision_id = sha256(raw.encode("utf-8")).hexdigest()[:32]
        cursor = self.connection.execute(
            """INSERT INTO market_candle_revisions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(revision_id) DO NOTHING""",
            (
                revision_id, symbol, timeframe, observed.timestamp.isoformat(),
                archived["open"], archived["high"], archived["low"], archived["close"], archived["volume"], archived["spread"],
                observed.open, observed.high, observed.low, observed.close, observed.volume, observed.spread,
                detected_at.isoformat(),
            ),
        )
        return cursor.rowcount
