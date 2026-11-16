"""Run a separate descriptive post-mortem for ALIF's locked forward-OOS sample.

This command uses completed MT5 candles only and contains no execution imports.
"""

from dataclasses import replace

from app.bootstrap import Bootstrap
from app.liquidity_research import LiquidityResearchService
from engines.oos_post_mortem_engine import OOSPostMortemEngine
from infrastructure.mt5.connector import MT5Connector
from repositories.experiment_repository import ExperimentRepository
from repositories.post_mortem_repository import PostMortemRepository
from reports.post_mortem_report import OOSPostMortemReport
from research.signal_selection import select_independent_events


def main() -> None:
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
            symbol, timeframe, config["trading"].get("research_history_bars", config["trading"]["history_bars"])
        )
        contract = connector.get_contract_spec(symbol)

        service = LiquidityResearchService(bootstrap.database.connection, config)
        state = service.state_engine.build(symbol, timeframe, candles, service.atr_period, service.swing_length, service.swing_length)
        lock = ExperimentRepository(bootstrap.database.connection).lock_or_get(
            service.validation.experiment_id, service._strategy_payload(symbol, timeframe), state.as_of
        )
        validation = replace(service.validation, oos_start_at=lock.oos_start_at)
        liquidity = service.liquidity_engine.build(state)
        events = service.backtest_event_study.analyze(state, liquidity.levels)
        selected_events = select_independent_events(
            events, liquidity.levels, service.signal_selection, service.liquidity_config
        )
        trades = service.backtester.run(state.candles, selected_events, contract)
        study = OOSPostMortemEngine(service.atr_period).analyze(
            experiment_id=validation.experiment_id,
            config_hash=lock.config_hash,
            oos_start_at=lock.oos_start_at,
            candles=state.candles,
            trades=trades,
            events=selected_events,
            levels=liquidity.levels,
        )
        PostMortemRepository(bootstrap.database.connection).save(study)
        print(OOSPostMortemReport().render(study))
    finally:
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
