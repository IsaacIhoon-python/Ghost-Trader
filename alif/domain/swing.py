from dataclasses import dataclass
from datetime import datetime

from domain.enums import (
    Session,
    SwingType,
    SwingClassification
)


@dataclass(slots=True)
class SwingPoint:

    swing_id: str

    timestamp: datetime

    confirmed_at: datetime

    price: float

    swing_type: SwingType

    classification: SwingClassification

    strength: float

    session: Session
