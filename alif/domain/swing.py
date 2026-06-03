from dataclasses import dataclass
from datetime import datetime

from domain.enums import (
    Session,
    SwingType,
    SwingClassification
)


@dataclass(slots=True)
class SwingPoint:
    timestamp: datetime

    price: float

    swing_type: SwingType

    classification: SwingClassification

    strength: float

    session: Session