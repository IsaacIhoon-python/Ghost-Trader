from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class LiquidityCluster:
    cluster_id: str
    side: str
    price: float
    created_at: datetime
    member_ids: tuple[str, ...]
    atr: float
    normalized_width: float
    cluster_strength: float
