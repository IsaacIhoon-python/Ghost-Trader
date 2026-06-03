from datetime import datetime

import MetaTrader5 as mt5

from domain.candle import Candle


TIMEFRAME_MAP = {
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}


class MT5Connector:

    def initialize(self):

        if not mt5.initialize():

            raise RuntimeError(
                "Failed to initialize MT5."
            )

        return True

    def shutdown(self):

        mt5.shutdown()

    def get_historical_candles(
        self,
        symbol: str,
        timeframe: str,
        count: int
    ) -> list[Candle]:

        rates = mt5.copy_rates_from_pos(
            symbol,
            TIMEFRAME_MAP[timeframe],
            0,
            count
        )

        candles = []

        for rate in rates:

            candles.append(
                Candle(
                    timestamp=datetime.fromtimestamp(
                        rate["time"]
                    ),
                    open=rate["open"],
                    high=rate["high"],
                    low=rate["low"],
                    close=rate["close"],
                    volume=rate["tick_volume"],
                    spread=rate["spread"]
                )
            )

        return candles
        