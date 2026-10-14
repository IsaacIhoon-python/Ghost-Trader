from app.bootstrap import Bootstrap
from app.liquidity_research import LiquidityResearchService
from infrastructure.mt5.connector import MT5Connector


def main():
    bootstrap = Bootstrap()
    connector = None

    try:
        bootstrap.initialize()
        config = bootstrap.config
        symbol = config["trading"]["symbol"]
        timeframe = config["trading"]["timeframe"]

        connector = MT5Connector(config.get("mt5", {}).get("terminal_path"))
        connector.initialize()
        candles = connector.get_historical_candles(
            symbol=symbol,
            timeframe=timeframe,
            count=config["trading"].get("research_history_bars", config["trading"]["history_bars"]),
        )
        contract = connector.get_contract_spec(symbol)

        service = LiquidityResearchService(bootstrap.database.connection, config)
        print(service.analyze(symbol, timeframe, candles, contract))
    finally:
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
