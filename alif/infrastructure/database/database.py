import sqlite3


class Database:

    def __init__(self, db_name: str):
        self.db_name = db_name
        self.connection = None

    def connect(self):

        self.connection = sqlite3.connect(
            self.db_name
        )
        self.connection.row_factory = sqlite3.Row

        return self.connection

    def initialize(self):

        cursor = self.connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS candles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL,
                spread REAL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS swings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                swing_id TEXT,
                timestamp TEXT NOT NULL,
                confirmed_at TEXT,
                price REAL NOT NULL,
                swing_type TEXT NOT NULL,
                classification TEXT NOT NULL,
                strength REAL NOT NULL,
                session TEXT NOT NULL
            )
            """
        )

        # Existing Sprint 1 databases lack the two fields required for stable,
        # idempotent research records. SQLite only permits additive migrations.
        swing_columns = {row[1] for row in cursor.execute("PRAGMA table_info(swings)")}
        if "swing_id" not in swing_columns:
            cursor.execute("ALTER TABLE swings ADD COLUMN swing_id TEXT")
        if "confirmed_at" not in swing_columns:
            cursor.execute("ALTER TABLE swings ADD COLUMN confirmed_at TEXT")
        cursor.execute("UPDATE swings SET swing_id = 'legacy-' || id WHERE swing_id IS NULL")
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_swings_swing_id ON swings(swing_id)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS liquidity_levels (
                liquidity_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                liquidity_type TEXT NOT NULL,
                price REAL NOT NULL,
                created_at TEXT NOT NULL,
                confirmed_at TEXT,
                source_swing_ids TEXT NOT NULL,
                strength REAL NOT NULL,
                freshness_factor REAL NOT NULL,
                cluster_strength REAL NOT NULL,
                liquidity_score REAL NOT NULL,
                cluster_id TEXT,
                is_active INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE'
            )
            """
        )
        liquidity_columns = {row[1] for row in cursor.execute("PRAGMA table_info(liquidity_levels)")}
        if "confirmed_at" not in liquidity_columns:
            cursor.execute("ALTER TABLE liquidity_levels ADD COLUMN confirmed_at TEXT")
        if "status" not in liquidity_columns:
            cursor.execute("ALTER TABLE liquidity_levels ADD COLUMN status TEXT NOT NULL DEFAULT 'ACTIVE'")
        cursor.execute("UPDATE liquidity_levels SET confirmed_at = created_at WHERE confirmed_at IS NULL")

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS liquidity_clusters (
                cluster_id TEXT PRIMARY KEY,
                side TEXT NOT NULL,
                price REAL NOT NULL,
                created_at TEXT NOT NULL,
                member_ids TEXT NOT NULL,
                atr REAL NOT NULL,
                normalized_width REAL NOT NULL,
                cluster_strength REAL NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_liquidity_rank ON liquidity_levels(liquidity_score DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS crt_setups (
                setup_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                direction TEXT NOT NULL,
                status TEXT NOT NULL,
                daily_started_at TEXT NOT NULL,
                daily_ended_at TEXT NOT NULL,
                daily_high REAL NOT NULL,
                daily_low REAL NOT NULL,
                london_started_at TEXT NOT NULL,
                london_ended_at TEXT NOT NULL,
                london_high REAL NOT NULL,
                london_low REAL NOT NULL,
                sweep_at TEXT NOT NULL,
                sweep_price REAL NOT NULL,
                structure_at TEXT NOT NULL,
                structure_type TEXT NOT NULL,
                fvg_lower REAL NOT NULL,
                fvg_upper REAL NOT NULL,
                entry_price REAL NOT NULL,
                stop_loss REAL NOT NULL,
                target_price REAL NOT NULL,
                detected_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                invalidated_at TEXT
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_crt_setups_status ON crt_setups(status, detected_at DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS liquidity_events (
                event_id TEXT PRIMARY KEY,
                liquidity_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                direction TEXT NOT NULL,
                touched_at TEXT NOT NULL,
                taken_at TEXT NOT NULL,
                swept_at TEXT NOT NULL,
                first_known_at TEXT NOT NULL,
                entry_price REAL NOT NULL,
                stop_price REAL NOT NULL,
                target_price REAL NOT NULL,
                structure_at TEXT,
                structure_type TEXT,
                outcome_status TEXT NOT NULL,
                observed_until TEXT NOT NULL,
                mfe REAL NOT NULL,
                mae REAL NOT NULL,
                time_to_target_seconds REAL,
                time_to_invalidation_seconds REAL,
                path_type TEXT
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_liquidity_events_outcome ON liquidity_events(outcome_status, swept_at DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS experiment_locks (
                experiment_id TEXT PRIMARY KEY,
                config_hash TEXT NOT NULL,
                oos_start_at TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS research_snapshots (
                snapshot_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                as_of TEXT NOT NULL,
                input_started_at TEXT NOT NULL,
                input_candle_count INTEGER NOT NULL,
                data_fresh INTEGER NOT NULL,
                data_gap_count INTEGER NOT NULL,
                liquidity_level_count INTEGER NOT NULL,
                crt_setup_count INTEGER NOT NULL,
                event_count INTEGER NOT NULL,
                oos_closed_trades INTEGER,
                oos_expectancy REAL,
                validation_passed INTEGER,
                captured_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_research_snapshots_latest ON research_snapshots(symbol, timeframe, as_of DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS oos_post_mortem_studies (
                study_id TEXT PRIMARY KEY,
                experiment_id TEXT NOT NULL,
                config_hash TEXT NOT NULL,
                as_of TEXT NOT NULL,
                oos_start_at TEXT NOT NULL,
                input_candle_count INTEGER NOT NULL,
                closed_trades INTEGER NOT NULL,
                net_pnl REAL NOT NULL,
                expectancy REAL,
                buckets_json TEXT NOT NULL,
                captured_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_oos_post_mortem_latest "
            "ON oos_post_mortem_studies(experiment_id, as_of DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS research_pre_registrations (
                hypothesis_id TEXT PRIMARY KEY,
                parent_experiment_id TEXT NOT NULL,
                source_study_id TEXT NOT NULL,
                config_hash TEXT NOT NULL,
                config_payload TEXT NOT NULL,
                evaluation_start_at TEXT NOT NULL,
                min_oos_closed_trades INTEGER NOT NULL,
                min_oos_expectancy REAL NOT NULL,
                rationale TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS pattern_observation_snapshots (
                snapshot_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                as_of TEXT NOT NULL,
                input_started_at TEXT NOT NULL,
                input_candle_count INTEGER NOT NULL,
                data_fresh INTEGER NOT NULL,
                data_gap_count INTEGER NOT NULL,
                cells_json TEXT NOT NULL,
                captured_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_pattern_observation_latest "
            "ON pattern_observation_snapshots(symbol, timeframe, as_of DESC)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS market_candle_archive (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL NOT NULL,
                spread REAL NOT NULL,
                first_seen_at TEXT NOT NULL,
                PRIMARY KEY (symbol, timeframe, timestamp)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS market_candle_revisions (
                revision_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                archived_open REAL NOT NULL,
                archived_high REAL NOT NULL,
                archived_low REAL NOT NULL,
                archived_close REAL NOT NULL,
                archived_volume REAL NOT NULL,
                archived_spread REAL NOT NULL,
                observed_open REAL NOT NULL,
                observed_high REAL NOT NULL,
                observed_low REAL NOT NULL,
                observed_close REAL NOT NULL,
                observed_volume REAL NOT NULL,
                observed_spread REAL NOT NULL,
                detected_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_market_candle_revisions_lookup "
            "ON market_candle_revisions(symbol, timeframe, timestamp)"
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS research_experiments (
                experiment_id TEXT PRIMARY KEY,
                version TEXT NOT NULL,
                strategy_family TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS account_profiles (
                profile_id TEXT PRIMARY KEY,
                account_login INTEGER NOT NULL,
                server TEXT NOT NULL,
                terminal_path TEXT NOT NULL,
                allowed_symbols TEXT NOT NULL,
                mode TEXT NOT NULL,
                authorization_started_at TEXT NOT NULL,
                authorization_expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS execution_controls (
                control_id INTEGER PRIMARY KEY CHECK (control_id = 1),
                active INTEGER NOT NULL,
                reason TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS execution_intents (
                setup_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                broker_ticket INTEGER
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS execution_audit (
                audit_id TEXT PRIMARY KEY,
                occurred_at TEXT NOT NULL,
                setup_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                detail TEXT NOT NULL,
                broker_ticket INTEGER
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_execution_audit_setup ON execution_audit(setup_id, occurred_at)")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_equity_baselines (
                trading_date TEXT PRIMARY KEY,
                start_equity REAL NOT NULL,
                recorded_at TEXT NOT NULL
            )
            """
        )

        self.connection.commit()

    def close(self):

        if self.connection:
            self.connection.close()
