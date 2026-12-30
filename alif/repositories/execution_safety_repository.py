from datetime import date, datetime, timezone
from uuid import uuid4

from domain.execution_safety import ExecutionAuditRecord


class ExecutionSafetyRepository:
    """Persistent kill switch, one-shot setup reservation, and immutable audit log."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def kill_switch_active(self) -> bool:
        row = self.connection.execute("SELECT active FROM execution_controls WHERE control_id = 1").fetchone()
        return True if row is None else bool(row["active"])

    def set_kill_switch(self, active: bool, reason: str, now: datetime | None = None) -> None:
        occurred_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        with self.connection:
            self.connection.execute(
                """INSERT INTO execution_controls(control_id, active, reason, changed_at) VALUES (1, ?, ?, ?)
                ON CONFLICT(control_id) DO UPDATE SET active=excluded.active, reason=excluded.reason, changed_at=excluded.changed_at""",
                (int(active), reason, occurred_at),
            )

    def claim_setup(self, setup_id: str, now: datetime | None = None) -> bool:
        occurred_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO execution_intents(setup_id, status, created_at, updated_at, broker_ticket) VALUES (?, 'RESERVED', ?, ?, NULL) ON CONFLICT(setup_id) DO NOTHING",
                (setup_id, occurred_at, occurred_at),
            )
        return cursor.rowcount == 1

    def mark_setup(self, setup_id: str, status: str, broker_ticket: int | None = None, now: datetime | None = None) -> None:
        occurred_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        with self.connection:
            self.connection.execute(
                "UPDATE execution_intents SET status = ?, updated_at = ?, broker_ticket = ? WHERE setup_id = ?",
                (status, occurred_at, broker_ticket, setup_id),
            )

    def audit(self, setup_id: str, event_type: str, detail: str, broker_ticket: int | None = None, now: datetime | None = None) -> ExecutionAuditRecord:
        occurred_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        record = ExecutionAuditRecord(uuid4().hex, occurred_at, setup_id, event_type, detail, broker_ticket)
        with self.connection:
            self.connection.execute(
                "INSERT INTO execution_audit VALUES (?, ?, ?, ?, ?, ?)",
                (record.audit_id, record.occurred_at.isoformat(), record.setup_id, record.event_type, record.detail, record.broker_ticket),
            )
        return record

    def get_or_record_daily_start_equity(
        self, trading_date: date, current_equity: float, now: datetime | None = None
    ) -> float:
        """Persist the first observed equity for a UTC trading date and never overwrite it."""
        if current_equity <= 0:
            raise ValueError("Current equity must be positive to record a daily baseline.")
        date_key = trading_date.isoformat()
        recorded_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        with self.connection:
            self.connection.execute(
                """INSERT INTO daily_equity_baselines(trading_date, start_equity, recorded_at)
                VALUES (?, ?, ?)
                ON CONFLICT(trading_date) DO NOTHING""",
                (date_key, float(current_equity), recorded_at),
            )
        row = self.connection.execute(
            "SELECT start_equity FROM daily_equity_baselines WHERE trading_date = ?",
            (date_key,),
        ).fetchone()
        return float(row["start_equity"])

    def pending_intents(self) -> list[dict]:
        """Return RESERVED or SUBMITTED intents requiring broker reconciliation after restart."""
        rows = self.connection.execute(
            """SELECT setup_id, status, created_at, updated_at, broker_ticket
            FROM execution_intents
            WHERE status IN ('RESERVED', 'SUBMITTED')
            ORDER BY created_at, setup_id"""
        ).fetchall()
        return [dict(row) for row in rows]
