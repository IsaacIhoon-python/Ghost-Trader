from datetime import datetime

from domain.enums import EventOutcomeStatus, PathType, StructureType, TradeDirection
from domain.liquidity_event import LiquidityEvent


class LiquidityEventRepository:
    def __init__(self, connection) -> None:
        self.connection = connection

    def save_many(self, events: list[LiquidityEvent]) -> None:
        with self.connection:
            self.connection.executemany(
                """
                INSERT INTO liquidity_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    structure_at=excluded.structure_at, structure_type=excluded.structure_type,
                    outcome_status=excluded.outcome_status, observed_until=excluded.observed_until,
                    mfe=excluded.mfe, mae=excluded.mae,
                    time_to_target_seconds=excluded.time_to_target_seconds,
                    time_to_invalidation_seconds=excluded.time_to_invalidation_seconds,
                    path_type=excluded.path_type
                """,
                [self._row(event) for event in events],
            )

    def all(self) -> list[LiquidityEvent]:
        rows = self.connection.execute("SELECT * FROM liquidity_events ORDER BY swept_at, event_id").fetchall()
        return [self._to_event(row) for row in rows]

    @staticmethod
    def _row(event: LiquidityEvent) -> tuple:
        return (
            event.event_id, event.liquidity_id, event.symbol, event.timeframe, event.direction.value,
            event.touched_at.isoformat(), event.taken_at.isoformat(), event.swept_at.isoformat(), event.first_known_at.isoformat(),
            event.entry_price, event.stop_price, event.target_price,
            None if event.structure_at is None else event.structure_at.isoformat(),
            None if event.structure_type is None else event.structure_type.value,
            event.outcome_status.value, event.observed_until.isoformat(), event.mfe, event.mae,
            event.time_to_target_seconds, event.time_to_invalidation_seconds,
            None if event.path_type is None else event.path_type.value,
        )

    @staticmethod
    def _to_event(row) -> LiquidityEvent:
        parse = datetime.fromisoformat
        return LiquidityEvent(
            event_id=row["event_id"], liquidity_id=row["liquidity_id"], symbol=row["symbol"], timeframe=row["timeframe"],
            direction=TradeDirection(row["direction"]), touched_at=parse(row["touched_at"]), taken_at=parse(row["taken_at"]),
            swept_at=parse(row["swept_at"]), first_known_at=parse(row["first_known_at"]), entry_price=row["entry_price"],
            stop_price=row["stop_price"], target_price=row["target_price"],
            structure_at=None if row["structure_at"] is None else parse(row["structure_at"]),
            structure_type=None if row["structure_type"] is None else StructureType(row["structure_type"]),
            outcome_status=EventOutcomeStatus(row["outcome_status"]), observed_until=parse(row["observed_until"]),
            mfe=row["mfe"], mae=row["mae"], time_to_target_seconds=row["time_to_target_seconds"],
            time_to_invalidation_seconds=row["time_to_invalidation_seconds"],
            path_type=None if row["path_type"] is None else PathType(row["path_type"]),
        )
