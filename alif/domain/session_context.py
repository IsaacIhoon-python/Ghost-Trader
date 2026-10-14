from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SessionWindowState:
    name: str
    timezone_name: str
    local_time: datetime
    start_hour: int
    end_hour: int
    active: bool


@dataclass(frozen=True, slots=True)
class SessionContext:
    as_of: datetime
    windows: tuple[SessionWindowState, ...]
