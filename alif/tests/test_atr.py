from infrastructure.mt5.connector import MT5Connector
from engines.atr_engine import ATREngine


def main():

    connector = MT5Connector()

    connector.initialize()

    candles = connector.get_historical_candles(
        symbol="XAUUSD",
        timeframe="M5",
        count=100
    )

    print(f"Loaded {len(candles)} candles")

    atr_engine = ATREngine()

    result = atr_engine.calculate(candles)

    print("\nATR RESULT")
    print("=" * 40)
    print("ATR:", result.value)
    print("State:", result.volatility_state)

    connector.shutdown()


if __name__ == "__main__":
    main()