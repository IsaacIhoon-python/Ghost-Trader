from dataclasses import dataclass
from datetime import datetime

from domain.enums import StructureType, TradeDirection


@dataclass(frozen=True, slots=True)
class StructureBreak:
    direction: TradeDirection
    structure_type: StructureType
    confirmed_at: datetime
    price: float
    source_index: int
