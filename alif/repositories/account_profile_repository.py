import json
from datetime import datetime

from domain.account_profile import AccountMode, AccountProfile


class AccountProfileRepository:
    """Local account metadata only. Passwords are deliberately never stored."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def save(self, profile: AccountProfile) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO account_profiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    account_login=excluded.account_login, server=excluded.server,
                    terminal_path=excluded.terminal_path, allowed_symbols=excluded.allowed_symbols,
                    mode=excluded.mode, authorization_started_at=excluded.authorization_started_at,
                    authorization_expires_at=excluded.authorization_expires_at
                """,
                self._row(profile),
            )

    def list_all(self) -> list[AccountProfile]:
        rows = self.connection.execute("SELECT * FROM account_profiles ORDER BY profile_id").fetchall()
        return [self._from_row(row) for row in rows]

    @staticmethod
    def _row(profile: AccountProfile) -> tuple:
        return (
            profile.profile_id, profile.account_login, profile.server, profile.terminal_path,
            json.dumps(profile.allowed_symbols), profile.mode.value, profile.authorization_started_at.isoformat(),
            profile.authorization_expires_at.isoformat(), profile.created_at.isoformat(),
        )

    @staticmethod
    def _from_row(row) -> AccountProfile:
        parse = datetime.fromisoformat
        return AccountProfile(
            row["profile_id"], row["account_login"], row["server"], row["terminal_path"],
            tuple(json.loads(row["allowed_symbols"])), AccountMode(row["mode"]),
            parse(row["authorization_started_at"]), parse(row["authorization_expires_at"]), parse(row["created_at"]),
        )
