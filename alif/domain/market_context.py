from dataclasses import dataclass

from domain.candle import Candle
from domain.enums import Session


@dataclass(slots=True)
class MarketContext:
    symbol: str

    timeframe: str

    candles: list[Candle]

    current_session: Session

    atr: float