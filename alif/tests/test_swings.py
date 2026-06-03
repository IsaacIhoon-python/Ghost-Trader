from infrastructure.mt5.connector import MT5Connector

from engines.atr_engine import ATREngine
from engines.swing_engine import SwingEngine

from domain.enums import Session


def main():

    connector = MT5Connector()
    connector.initialize()

    candles = connector.get_historical_candles(
        symbol="XAUUSD",
        timeframe="M5",
        count=100
    )

    atr_engine = ATREngine()
    atr_result = atr_engine.calculate(candles)

    swing_engine = SwingEngine()

    swings = swing_engine.detect(
        candles=candles,
        atr=atr_result.value,
        session=Session.NEW_YORK
    )

    print("\nSWINGS DETECTED")
    print("=" * 50)

    for swing in swings[:10]:

        print(
            f"{swing.swing_type.value:<5} | "
            f"{swing.timestamp} | "
            f"{swing.price:.2f} | "
            f"{swing.classification.value} | "
            f"strength={swing.strength}"
        )

    print("\nTotal Swings:", len(swings))

    connector.shutdown()


if __name__ == "__main__":
    main()