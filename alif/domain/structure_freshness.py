from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StructureFreshness:
    source_id: str
    source_type: str
    age_hours: float
    factor: float
    expired: bool
