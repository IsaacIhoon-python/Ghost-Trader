from infrastructure.mt5.connector import MT5Connector
from infrastructure.database.database import Database

from repositories.swing_repository import SwingRepository

from engines.atr_engine import ATREngine
from engines.swing_engine import SwingEngine

from domain.enums import Session


def main():

    db = Database("alif.db")

    connection = db.connect()

    db.initialize()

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

    repository = SwingRepository(connection)

    repository.save_many(swings)

    cursor = connection.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM swings"
    )

    count = cursor.fetchone()[0]

    print("\nDATABASE TEST")
    print("=" * 40)
    print("Swings Saved:", count)

    connector.shutdown()
    db.close()


if __name__ == "__main__":
    main()