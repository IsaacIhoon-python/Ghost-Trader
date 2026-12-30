# ALIF — Quantitative XAUUSD Research & Validation Platform

ALIF is a modular, research-first quantitative trading platform for `XAUUSD` (Gold) connected to **MetaTrader 5** (`Deriv-Demo`). All automated execution is **disabled by default** (`execution.enabled: false`) and gated behind strict out-of-sample forward validation, demo-only account checks, and manual operator confirmation.

---

## Quick Start (Windows / PowerShell)

All commands run from `alif/` using the project virtual environment:

```powershell
cd alif
.\.venv\Scripts\python.exe -m pytest -q
```

### Daily Read-Only Validators (Deriv-Demo MT5 Must Be Open)

```powershell
# 1. H1-5d stale breakout forward validation (pre-registered)
.\.venv\Scripts\python.exe -m app.h1_breakout_validator --preset h1-5d

# 2. H4-20d stale breakout forward validation (pre-registered)
.\.venv\Scripts\python.exe -m app.h1_breakout_validator --preset h4-20d

# 3. M5 liquidity research snapshot & lock monitor
.\.venv\Scripts\python.exe -m app.main
```

None of these commands place, modify, or cancel orders.

---

## Verified Broker Conditions (`Deriv-Demo` MT5 Standard)

| Spec | Value |
|---|---|
| Server / Account | `Deriv-Demo` — `CFDs \| Standard` (`10,000 USD`, Demo) |
| Symbol / Digits / Point | `XAUUSD` / `2` / `0.01` |
| Contract Size | `100 XAU` (`min=0.01`, `max=10.0`, `step=0.01`) |
| Commission | `0.0` USD/lot (spread-only, floating spread) |
| Filling Mode | `ORDER_FILLING_FOK` (`filling_mask=1`, discovered dynamically) |
| Stops Level | `20` points (`$0.20` min SL/TP distance) |
| Overnight Swaps | Long `-45` pts / Short `+20` pts (`Wednesday` `3x`) |

---

## Active Research Locks & Pre-Registrations (`alif/alif.db`)

| ID | Table | Forward Start (UTC) | Status / Notes |
|---|---|---|---|
| `xauusd-m5-liquidity-v1` | `experiment_locks` | `2026-10-09T20:35:00Z` | Legacy v1 (superseded — pre-bugfix `sl==tp` issue) |
| `xauusd-m5-swing-high-only-v1` | `research_pre_registrations` | `2026-11-16T09:55:00Z` | Forward OOS lost (`-$7.34`, `NOT VALIDATED`) |
| `xauusd-m5-liquidity-v2` | `experiment_locks` | `2026-12-29T18:15:00Z` | Clean baseline; historical 18m coin-flip (`-0.022R`) |
| **`xauusd-h1-stale-breakout-v1`** | `research_pre_registrations` | `2026-12-29T23:00:00Z` | **Active lead** (`6.8y`: `+0.102R`, `PF 1.25`, `n=626`) |
| **`xauusd-h4-stale-breakout-v1`** | `research_pre_registrations` | `2026-12-30T00:00:00Z` | **Active lead** (`6.3y`: `+0.199R`, `PF 1.24`, `maxDD 9.6R`, `7/7` yrs+) |

> **Research finding (2026-12-29):** The `H1(5d) + H4(20d)` stale-swing breakout continuation rule is a **metals/momentum effect** (`XAUUSD` and `XAGUSD` positive on both timeframes; `EURUSD`, `GBPUSD`, `AUDUSD` negative on both). Combined parallel portfolio over `6.26` overlapping years: `n=718`, `+92.0R`, `mean_R=+0.128R`, `Sharpe=0.89`, `95% CI [+0.023R, +0.232R]`, monthly correlation `+0.329`. **Still NOT live-ready** — waiting for clean forward OOS validation (`>= 30` closed trades per sleeve).

---

## Safety & Execution Controls

- `execution.enabled` in `config/settings.yaml` is **`false`**.
- Draft risk limits: `risk_per_trade: 0.0025` (`0.25%`), `daily_loss_limit: 0.01` (`1%`), `max_open_risk: 0.01` (`1%`).
- `MT5OrderRouter` discovers broker `filling_mode`, enforces `trade_stops_level`, and **refuses non-demo accounts** when `require_demo=True`.
- `ExecutionSafetyRepository` maintains:
  - Fail-closed persistent kill switch (`execution_controls`).
  - One-shot setup deduplication (`execution_intents`).
  - Immutable audit log (`execution_audit`).
  - Persisted first-seen UTC start-of-day equity baseline (`daily_equity_baselines`).
- `MT5ExecutionMonitor.reconcile_pending()` provides read-only restart recovery by matching all `RESERVED`/`SUBMITTED` intents against live MT5 positions and pending orders.

---

## Repository Layout

- `app/` — CLI entry points (`main.py`, `h1_breakout_validator.py`, `pattern_observer.py`, `post_mortem.py`, `candidate_validator.py`, `validator_watchdog.py`).
- `domain/` — Pure immutable domain models & enums (zero MT5/SQLite coupling).
- `engines/` — Causal engines (`atr`, `swing`, `liquidity`, `crt`, `order_block`, `fvg`, `stale_breakout`, `execution_gate`, `execution_risk`, `timezone_aware_session`).
- `research/` — Event study, cost-aware backtester, rolling walk-forward, bootstrap/Monte Carlo/Bonferroni z-test.
- `infrastructure/` — MT5 connector, order router, read-only execution monitor, SQLite schema, config, logging.
- `repositories/` — Idempotent SQLite persistence repositories.
- `reports/` — Human-readable non-actionable report renderers.
- `tests/` — Deterministic unit, causality, migration, and safety tests.

---

## Operations, Backup & Rollback

- **Database backup:** `alif/alif.db` and `*.bak*` are gitignored. Before any manual schema/data migration, copy `alif/alif.db` to `alif/alif.db.bak-<date>`.
- **Never mutate locked configs:** Do not modify strategy settings for any locked `experiment_id` or `hypothesis_id`; create a new versioned ID instead.
- **Rollback:** All commits are atomic and individually reversible via `git revert <commit-hash>`.
- **Data integrity invariant:** All `Candle` numeric fields are coerced to native Python `float` so `MetaTrader5` numpy scalars are never written to SQLite as `BLOB`s.
