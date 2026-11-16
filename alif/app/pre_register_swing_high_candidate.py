"""Freeze the future-only SWING_HIGH hypothesis; this module cannot trade."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

from app.bootstrap import Bootstrap
from app.liquidity_research import LiquidityResearchService
from domain.pre_registration import PreRegistration
from repositories.post_mortem_repository import PostMortemRepository
from repositories.pre_registration_repository import PreRegistrationRepository
from reports.pre_registration_report import PreRegistrationReport


HYPOTHESIS_ID = "xauusd-m5-swing-high-only-v1"


def next_m5_boundary(now: datetime) -> datetime:
    """Return a strictly future UTC boundary, ensuring no candle is pre-observed."""
    current = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    return current + timedelta(minutes=5 - (current.minute % 5))


def main() -> None:
    bootstrap = Bootstrap()
    try:
        bootstrap.initialize()
        config = bootstrap.config
        symbol = config["trading"]["symbol"]
        timeframe = config["trading"]["timeframe"]
        service = LiquidityResearchService(bootstrap.database.connection, config)
        repository = PreRegistrationRepository(bootstrap.database.connection)
        existing = repository.get(HYPOTHESIS_ID)
        if existing is not None:
            print(PreRegistrationReport().render(existing))
            return
        source = PostMortemRepository(bootstrap.database.connection).latest(service.validation.experiment_id)
        if source is None:
            raise RuntimeError("Run the OOS post-mortem before pre-registering a candidate.")
        payload = service._strategy_payload(symbol, timeframe)
        payload["strategy_version"] = HYPOTHESIS_ID
        payload["signal_selection"] = {
            **payload["signal_selection"],
            "allowed_liquidity_types": ["SWING_HIGH"],
        }
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        registration = PreRegistration(
            hypothesis_id=HYPOTHESIS_ID,
            parent_experiment_id=service.validation.experiment_id,
            source_study_id=source.study_id,
            config_hash=sha256(serialized.encode("utf-8")).hexdigest(),
            config_payload=serialized,
            evaluation_start_at=next_m5_boundary(datetime.now(timezone.utc)),
            min_oos_closed_trades=service.validation.min_oos_closed_trades,
            min_oos_expectancy=service.validation.min_oos_expectancy,
            rationale=(
                "The failed parent OOS post-mortem found positive descriptive expectancy for SWING_HIGH "
                "and negative expectancy for SWING_LOW. This candidate excludes SWING_LOW only; all other rules remain fixed."
            ),
            created_at=datetime.now(timezone.utc),
        )
        saved = repository.lock_or_get(registration)
        print(PreRegistrationReport().render(saved))
    finally:
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
