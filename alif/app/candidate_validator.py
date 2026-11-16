"""Read-only validator for the separately pre-registered SWING_HIGH candidate."""

from hashlib import sha256
import json

from app.bootstrap import Bootstrap
from app.liquidity_research import LiquidityResearchService
from app.pre_register_swing_high_candidate import HYPOTHESIS_ID
from infrastructure.mt5.connector import MT5Connector
from repositories.pre_registration_repository import PreRegistrationRepository
from reports.candidate_validation_report import CandidateValidationReport
from research.candidate_validation import evaluate_pre_registered_candidate
from research.signal_selection import select_independent_events


def main() -> None:
    bootstrap = Bootstrap()
    connector = None
    try:
        bootstrap.initialize()
        registration = PreRegistrationRepository(bootstrap.database.connection).get(HYPOTHESIS_ID)
        if registration is None:
            raise RuntimeError("Pre-register the SWING_HIGH candidate before validating it.")
        if sha256(registration.config_payload.encode("utf-8")).hexdigest() != registration.config_hash:
            raise RuntimeError("Pre-registration payload hash mismatch; candidate validation is refused.")
        frozen_payload = json.loads(registration.config_payload)
        config = {**bootstrap.config, **frozen_payload}
        symbol = frozen_payload["symbol"]
        timeframe = frozen_payload["timeframe"]
        connector = MT5Connector(config.get("mt5", {}).get("terminal_path"))
        connector.initialize()
        candles = connector.get_historical_candles(
            symbol, timeframe, config["trading"].get("research_history_bars", config["trading"]["history_bars"])
        )
        contract = connector.get_contract_spec(symbol)
        service = LiquidityResearchService(bootstrap.database.connection, config)
        state = service.state_engine.build(symbol, timeframe, candles, service.atr_period, service.swing_length, service.swing_length)
        liquidity = service.liquidity_engine.build(state)
        events = service.backtest_event_study.analyze(state, liquidity.levels)
        selected = select_independent_events(events, liquidity.levels, service.signal_selection, service.liquidity_config)
        trades = service.backtester.run(state.candles, selected, contract)
        result = evaluate_pre_registered_candidate(
            state.candles, trades, registration, service.backtester.config.initial_balance
        )
        print(CandidateValidationReport().render(registration, result))
    finally:
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
