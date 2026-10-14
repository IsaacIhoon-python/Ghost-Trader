from datetime import datetime
from zoneinfo import ZoneInfo

from domain.session_context import SessionContext, SessionWindowState
from engines.crt_engine import CRTConfig


class SessionContextEngine:
    """Timezone-aware descriptive context based on existing CRT research windows."""

    def __init__(self, config: CRTConfig) -> None:
        self.config = config

    def assess(self, as_of: datetime) -> SessionContext:
        if as_of.tzinfo is None:
            raise ValueError("Session context requires a timezone-aware timestamp.")
        london_end = self.config.london_reference_hour + 1
        return SessionContext(
            as_of=as_of,
            windows=(
                self._window(
                    "LONDON_REFERENCE",
                    self.config.london_timezone,
                    self.config.london_reference_hour,
                    london_end,
                    as_of,
                ),
                self._window(
                    "NEW_YORK_MANIPULATION",
                    self.config.new_york_timezone,
                    self.config.ny_manipulation_start_hour,
                    self.config.ny_manipulation_end_hour,
                    as_of,
                ),
            ),
        )

    @staticmethod
    def _window(name: str, timezone_name: str, start_hour: int, end_hour: int, as_of: datetime) -> SessionWindowState:
        if not 0 <= start_hour <= 23 or not 1 <= end_hour <= 24:
            raise ValueError("Session window hours must be within a single local day.")
        local_time = as_of.astimezone(ZoneInfo(timezone_name))
        active = start_hour <= local_time.hour < end_hour
        return SessionWindowState(name, timezone_name, local_time, start_hour, end_hour, active)
