from dataclasses import dataclass
from datetime import datetime

from domain.atr import ATRResult
from domain.candle import Candle
from domain.enums import Session
from domain.swing import SwingPoint


@dataclass(frozen=True, slots=True)
class MarketState:
    """A point-in-time snapshot composed only from completed candles."""

    symbol: str
    timeframe: str
    as_of: datetime
    candles: tuple[Candle, ...]
    atr: ATRResult
    session: Session
    swings: tuple[SwingPoint, ...]
