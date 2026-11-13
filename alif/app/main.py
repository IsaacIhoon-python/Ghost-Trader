import os
from pathlib import Path
import sys
from time import perf_counter

from app.bootstrap import Bootstrap
from app.liquidity_research import LiquidityResearchService
from app.validator_watchdog import (
    ValidatorAlreadyRunning,
    ValidatorRunLock,
    run_validator_worker,
)
from engines.market_data_health_engine import MarketDataHealthEngine
from infrastructure.mt5.connector import MT5Connector
from reports.market_data_health_report import MarketDataHealthReport


def _log_stage(logger, stage: str, started_at: float, status: str, **details: object) -> None:
    """Emit timing markers that remain available in watchdog timeout output."""
    fields = " ".join(f"{name}={value}" for name, value in details.items())
    message = (
        f"validator stage={stage} status={status} "
        f"elapsed_seconds={perf_counter() - started_at:.3f}"
    )
    if fields:
        message = f"{message} {fields}"
    if logger is None:
        print(message, file=sys.stderr, flush=True)
    else:
        logger.info(message)


def _run_worker() -> None:
    started_at = perf_counter()
    bootstrap = Bootstrap()
    connector = None

    try:
        _log_stage(None, "bootstrap", started_at, "starting")
        bootstrap.initialize()
        _log_stage(bootstrap.logger, "bootstrap", started_at, "complete")
        config = bootstrap.config
        symbol = config["trading"]["symbol"]
        timeframe = config["trading"]["timeframe"]

        connector = MT5Connector(config.get("mt5", {}).get("terminal_path"))
        _log_stage(bootstrap.logger, "mt5_connection", started_at, "starting")
        connector.initialize()
        _log_stage(bootstrap.logger, "mt5_connection", started_at, "complete")
        _log_stage(bootstrap.logger, "candle_download", started_at, "starting")
        candles = connector.get_historical_candles(
            symbol=symbol,
            timeframe=timeframe,
            count=config["trading"].get("research_history_bars", config["trading"]["history_bars"]),
        )
        _log_stage(bootstrap.logger, "candle_download", started_at, "complete", candles=len(candles))
        _log_stage(bootstrap.logger, "contract_lookup", started_at, "starting")
        contract = connector.get_contract_spec(symbol)
        _log_stage(bootstrap.logger, "contract_lookup", started_at, "complete")

        service = LiquidityResearchService(bootstrap.database.connection, config)
        _log_stage(bootstrap.logger, "market_data_health", started_at, "starting")
        health = MarketDataHealthEngine().assess(symbol, timeframe, tuple(candles))
        _log_stage(bootstrap.logger, "market_data_health", started_at, "complete")
        _log_stage(bootstrap.logger, "research_and_persistence", started_at, "starting")
        print(MarketDataHealthReport().render(health))
        print()
        print(service.analyze(symbol, timeframe, candles, contract, health))
        _log_stage(bootstrap.logger, "research_and_persistence", started_at, "complete")
    finally:
        _log_stage(bootstrap.logger, "cleanup", started_at, "starting")
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()
        _log_stage(bootstrap.logger, "cleanup", started_at, "complete")


def main() -> None:
    """Run validation in a bounded worker unless already inside that worker."""
    if "--worker" in sys.argv:
        _run_worker()
        return
    timeout_seconds = int(os.environ.get("ALIF_VALIDATOR_TIMEOUT_SECONDS", "180"))
    attempts = int(os.environ.get("ALIF_VALIDATOR_ATTEMPTS", "2"))
    working_directory = Path(__file__).resolve().parent.parent
    try:
        with ValidatorRunLock(working_directory / "logs" / "alif-validator.lock"):
            output = run_validator_worker(
                timeout_seconds=timeout_seconds,
                attempts=attempts,
                working_directory=working_directory,
            )
    except ValidatorAlreadyRunning as error:
        raise SystemExit(f"{error} This run is unverified; no replay was started.") from error
    sys.stdout.write(output.stdout)
    sys.stderr.write(output.stderr)


if __name__ == "__main__":
    main()
