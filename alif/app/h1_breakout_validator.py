"""Read-only validator and pre-registration CLI for stale breakout candidates.

Usage:
    python -m app.h1_breakout_validator --preset h1-5d
    python -m app.h1_breakout_validator --preset h4-20d --pre-register
    python -m app.h1_breakout_validator --preset h4-20d

This command is strictly read-only with respect to broker state and never routes orders.
"""

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import erfc, sqrt

from app.bootstrap import Bootstrap
from domain.pre_registration import PreRegistration
from engines.market_state_engine import MarketStateEngine
from engines.stale_breakout_engine import StaleBreakoutConfig, StaleBreakoutEngine, StaleBreakoutTrade
from infrastructure.mt5.connector import MT5Connector
from repositories.pre_registration_repository import PreRegistrationRepository


HYPOTHESIS_ID = "xauusd-h1-stale-breakout-v1"
PARENT_EXPERIMENT_ID = "xauusd-m5-liquidity-v2"
HISTORY_BARS = 40_000
MIN_OOS_TRADES = 30
MIN_OOS_EXPECTANCY = 0.0

PRESETS: dict[str, dict] = {
    "h1-5d": {
        "hypothesis_id": "xauusd-h1-stale-breakout-v1",
        "history_bars": 40_000,
        "boundary_hours": 1,
        "source_study_id": "h1-40k-forensic-2026-12-29",
        "config": StaleBreakoutConfig(),
        "rationale": (
            "Cross-timeframe H1 (40k bars, 2020-2026) and H4 (10k bars, 2020-2026) research found "
            "monotonic positive continuation expectancy on close-beyond breaks of aged swings (>=5d) "
            "with verified Deriv-Demo Standard costs and swaps; beats 97/100 random trials with zero look-ahead."
        ),
    },
    "h4-20d": {
        "hypothesis_id": "xauusd-h4-stale-breakout-v1",
        "history_bars": 10_000,
        "boundary_hours": 4,
        "source_study_id": "h1-h4-portfolio-2026-12-29",
        "config": StaleBreakoutConfig(timeframe="H4", min_age_hours=480.0, max_hold_bars=60),
        "rationale": (
            "Cross-timeframe H4 confirmation (10k bars, 2020-2026) of the aged-swing breakout rule: "
            "7/7 positive calendar years, maxDD 9.6R, mean_R=+0.199, monthly R correlation +0.329 with H1(5d)."
        ),
    },
}


def next_timeframe_boundary(now: datetime, boundary_hours: int = 1) -> datetime:
    """Return a strictly future UTC boundary aligned to ``boundary_hours``."""
    if boundary_hours < 1 or 24 % boundary_hours != 0:
        raise ValueError("boundary_hours must divide 24 evenly.")
    current = now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    step = boundary_hours - (current.hour % boundary_hours)
    return current + timedelta(hours=step)


def next_h1_boundary(now: datetime) -> datetime:
    """Return a strictly future UTC top-of-hour boundary so no bar is pre-observed."""
    return next_timeframe_boundary(now, 1)


def _payload(hypothesis_id: str, symbol: str, config: StaleBreakoutConfig) -> dict:
    return {
        "strategy_version": hypothesis_id,
        "symbol": symbol,
        "config": asdict(config),
    }


def _summarize(label: str, trades: list[StaleBreakoutTrade]) -> str:
    closed = [t for t in trades if t.exit_price is not None and not t.ambiguous and t.r_multiple is not None]
    amb = sum(t.ambiguous for t in trades)
    if not closed:
        return f"{label:<14} closed=0 amb={amb}"
    wins = sum(t.net_pnl > 0 for t in closed)
    losses = sum(t.net_pnl < 0 for t in closed)
    net = sum(t.net_pnl for t in closed)
    swap = sum(t.swap for t in closed)
    gp = sum(t.net_pnl for t in closed if t.net_pnl > 0)
    gl = abs(sum(t.net_pnl for t in closed if t.net_pnl < 0))
    pf = f"{gp / gl:.2f}" if gl > 0 else "inf"
    rs = [t.r_multiple for t in closed]
    mean_r = sum(rs) / len(rs)
    eq_r = peak_r = dd_r = 0.0
    for r in rs:
        eq_r += r
        peak_r = max(peak_r, eq_r)
        dd_r = max(dd_r, peak_r - eq_r)
    z_info = "z=n/a"
    if len(rs) >= 2:
        var = sum((r - mean_r) ** 2 for r in rs) / (len(rs) - 1)
        if var > 0:
            z = mean_r / sqrt(var / len(rs))
            p = erfc(abs(z) / sqrt(2.0))
            z_info = f"z={z:+.2f} p={p:.5f}"
    return (
        f"{label:<14} closed={len(closed):>3} W/L={wins}/{losses} amb={amb} "
        f"net={net:>8.2f} swap={swap:>7.2f} exp={net/len(closed):>6.2f} pf={pf} "
        f"mean_R={mean_r:+.3f} maxDD_R={dd_r:.1f} {z_info}"
    )


def _register(repo: PreRegistrationRepository, symbol: str, preset: dict) -> PreRegistration:
    hypothesis_id = preset["hypothesis_id"]
    existing = repo.get(hypothesis_id)
    if existing is not None:
        return existing
    config = preset["config"]
    serialized = json.dumps(_payload(hypothesis_id, symbol, config), sort_keys=True, separators=(",", ":"))
    registration = PreRegistration(
        hypothesis_id=hypothesis_id,
        parent_experiment_id=PARENT_EXPERIMENT_ID,
        source_study_id=preset["source_study_id"],
        config_hash=sha256(serialized.encode("utf-8")).hexdigest(),
        config_payload=serialized,
        evaluation_start_at=next_timeframe_boundary(datetime.now(timezone.utc), preset["boundary_hours"]),
        min_oos_closed_trades=MIN_OOS_TRADES,
        min_oos_expectancy=MIN_OOS_EXPECTANCY,
        rationale=preset["rationale"],
        created_at=datetime.now(timezone.utc),
    )
    return repo.lock_or_get(registration)


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only stale breakout validator.")
    parser.add_argument("--preset", choices=sorted(PRESETS), default="h1-5d", help="Strategy preset to validate.")
    parser.add_argument("--pre-register", action="store_true", help="Lock a strictly future forward-OOS protocol.")
    args = parser.parse_args()
    preset = PRESETS[args.preset]
    hypothesis_id = preset["hypothesis_id"]

    bootstrap = Bootstrap()
    connector = None
    try:
        bootstrap.initialize()
        repo = PreRegistrationRepository(bootstrap.database.connection)
        symbol = bootstrap.config["trading"]["symbol"]

        if args.pre_register:
            reg = _register(repo, symbol, preset)
            print("PRE-REGISTRATION LOCKED")
            print("=" * 86)
            print(f"hypothesis={reg.hypothesis_id} start={reg.evaluation_start_at.isoformat()}")
            print(f"hash={reg.config_hash}")
            print(f"gate: >= {reg.min_oos_closed_trades} closed forward OOS trades and expectancy >= {reg.min_oos_expectancy:.2f}")
            print("Research only: execution remains disabled.")
            return

        reg = repo.get(hypothesis_id)
        if reg is None:
            raise RuntimeError(
                f"Pre-register first with: python -m app.h1_breakout_validator --preset {args.preset} --pre-register"
            )
        if sha256(reg.config_payload.encode("utf-8")).hexdigest() != reg.config_hash:
            raise RuntimeError("Pre-registration payload hash mismatch; validation refused.")
        frozen = json.loads(reg.config_payload)
        config = StaleBreakoutConfig(**frozen["config"])
        symbol = frozen["symbol"]

        connector = MT5Connector(bootstrap.config.get("mt5", {}).get("terminal_path"))
        connector.initialize()
        resolved = connector.discover_symbol(symbol)
        candles = connector.get_available_historical_candles(
            resolved, config.timeframe, max_count=preset["history_bars"], page_size=10_000
        )
        contract = connector.get_contract_spec(resolved)

        state = MarketStateEngine().build(
            resolved, config.timeframe, candles, config.atr_period, config.swing_length, config.swing_length
        )
        engine = StaleBreakoutEngine(config)
        signals = engine.detect_signals(state, contract.point)
        trades = engine.simulate(state.candles, signals, contract)
        cutoff = reg.evaluation_start_at.astimezone(timezone.utc)
        forward = [t for t in trades if t.entered_at >= cutoff]
        forward_closed = [t for t in forward if t.exit_price is not None and not t.ambiguous]
        forward_exp = (sum(t.net_pnl for t in forward_closed) / len(forward_closed)) if forward_closed else None
        passed = (
            len(forward_closed) >= reg.min_oos_closed_trades
            and forward_exp is not None
            and forward_exp >= reg.min_oos_expectancy
        )
        print(f"{config.timeframe} STALE BREAKOUT VALIDATOR")
        print("=" * 86)
        print(f"hypothesis={reg.hypothesis_id} symbol={resolved} bars={len(candles)} start={cutoff.isoformat()}")
        print(f"window={candles[0].timestamp.isoformat()} .. {candles[-1].timestamp.isoformat()}")
        print(_summarize("HISTORY", trades))
        print(_summarize("FORWARD_OOS", forward))
        print(f"verdict={'PASS' if passed else 'NOT VALIDATED'} (requires >= {reg.min_oos_closed_trades} closed forward OOS trades and exp >= {reg.min_oos_expectancy:.2f})")
        print("Research only: no signal, chart action, or order submission is enabled.")
    finally:
        if connector:
            connector.shutdown()
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
