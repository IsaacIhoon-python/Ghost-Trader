from datetime import datetime, timezone
from math import exp


class FreshnessEngine:
    def factor(self, created_at: datetime, as_of: datetime, half_life_hours: float = 168.0) -> float:
        if half_life_hours <= 0:
            raise ValueError("Freshness half-life must be positive.")
        age_seconds = max(0.0, (as_of - created_at).total_seconds())
        return exp(-age_seconds / (half_life_hours * 3600.0))
