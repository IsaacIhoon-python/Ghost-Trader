from datetime import datetime

from domain.structure_freshness import StructureFreshness


class StructureFreshnessEngine:
    """Apply bounded age decay to descriptive market-structure objects."""

    def __init__(self, half_life_hours: float = 168.0, max_age_hours: float = 720.0) -> None:
        if half_life_hours <= 0 or max_age_hours <= 0:
            raise ValueError("Structure freshness periods must be positive.")
        self.half_life_hours = half_life_hours
        self.max_age_hours = max_age_hours

    def assess(self, source_id: str, source_type: str, formed_at: datetime, as_of: datetime) -> StructureFreshness:
        age_hours = (as_of - formed_at).total_seconds() / 3600
        if age_hours < 0:
            raise ValueError("A structure item cannot be assessed before it formed.")
        factor = 0.5 ** (age_hours / self.half_life_hours)
        return StructureFreshness(
            source_id=source_id,
            source_type=source_type,
            age_hours=age_hours,
            factor=factor,
            expired=age_hours > self.max_age_hours,
        )
