from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from domain.enums import Session


@dataclass(frozen=True, slots=True)
class TimezoneAwareSessionConfig:
    london_timezone: str = "Europe/London"
    london_start_hour: int = 8
    london_end_hour: int = 17
    new_york_timezone: str = "America/New_York"
    new_york_start_hour: int = 8
    new_york_end_hour: int = 17

    def __post_init__(self) -> None:
        for hour in (
            self.london_start_hour,
            self.london_end_hour,
            self.new_york_start_hour,
            self.new_york_end_hour,
        ):
            if not 0 <= hour <= 24:
                raise ValueError("Session hours must be between 0 and 24.")


class TimezoneAwareSessionEngine:
    """Candidate DST-aware market-session classifier for a future experiment."""

    def __init__(self, config: TimezoneAwareSessionConfig | None = None) -> None:
        self.config = config or TimezoneAwareSessionConfig()

    def determine_session(self, timestamp: datetime) -> Session:
        if timestamp.tzinfo is None:
            raise ValueError("Session classification requires a timezone-aware timestamp.")
        london_active = self._active(
            timestamp, self.config.london_timezone, self.config.london_start_hour, self.config.london_end_hour
        )
        new_york_active = self._active(
            timestamp, self.config.new_york_timezone, self.config.new_york_start_hour, self.config.new_york_end_hour
        )
        if london_active and new_york_active:
            return Session.OVERLAP
        if london_active:
            return Session.LONDON
        if new_york_active:
            return Session.NEW_YORK
        return Session.ASIA

    @staticmethod
    def _active(timestamp: datetime, timezone_name: str, start_hour: int, end_hour: int) -> bool:
        local_hour = timestamp.astimezone(ZoneInfo(timezone_name)).hour
        return start_hour <= local_hour < end_hour
