from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class AccountMode(Enum):
    RESEARCH = "RESEARCH"
    SIGNAL_ONLY = "SIGNAL_ONLY"
    EXECUTION = "EXECUTION"


@dataclass(frozen=True, slots=True)
class AccountIdentity:
    login: int
    server: str


@dataclass(frozen=True, slots=True)
class AccountProfile:
    profile_id: str
    account_login: int
    server: str
    terminal_path: str
    allowed_symbols: tuple[str, ...]
    mode: AccountMode
    authorization_started_at: datetime
    authorization_expires_at: datetime
    created_at: datetime

    def __post_init__(self) -> None:
        if self.account_login <= 0:
            raise ValueError("MT5 account login must be positive.")
        if not self.server or not self.terminal_path or not self.allowed_symbols:
            raise ValueError("Account profile requires server, terminal path, and at least one allowed symbol.")
        if self.authorization_expires_at <= self.authorization_started_at:
            raise ValueError("Authorization expiry must be after its start.")


@dataclass(frozen=True, slots=True)
class AccountAuthorization:
    profile_id: str
    account_matches: bool
    symbol_allowed: bool
    active: bool
    order_routing_allowed: bool
    reason: str
