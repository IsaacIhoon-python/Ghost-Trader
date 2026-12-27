import json
from datetime import datetime

from domain.enums import LiquidityStatus, LiquidityType
from domain.liquidity import LiquidityLevel
from domain.liquidity_cluster import LiquidityCluster
from domain.liquidity_report import LiquidityReport


class LiquidityRepository:
    """SQLite persistence with deterministic primary keys and UPSERT semantics."""

    def __init__(self, connection) -> None:
        self.connection = connection

    def save_report(self, report: LiquidityReport) -> None:
        with self.connection:
            self.connection.executemany(
                """
                INSERT INTO liquidity_levels (
                    liquidity_id, symbol, timeframe, liquidity_type, price, created_at,
                    confirmed_at, source_swing_ids, strength, freshness_factor,
                    cluster_strength, liquidity_score, cluster_id, is_active, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(liquidity_id) DO UPDATE SET
                    price=excluded.price, created_at=excluded.created_at,
                    confirmed_at=excluded.confirmed_at,
                    source_swing_ids=excluded.source_swing_ids, strength=excluded.strength,
                    freshness_factor=excluded.freshness_factor,
                    cluster_strength=excluded.cluster_strength,
                    liquidity_score=excluded.liquidity_score,
                    cluster_id=excluded.cluster_id, is_active=excluded.is_active,
                    status=excluded.status
                """,
                [self._level_row(level) for level in report.levels],
            )
            self.connection.executemany(
                """
                INSERT INTO liquidity_clusters (
                    cluster_id, side, price, created_at, member_ids, atr,
                    normalized_width, cluster_strength
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cluster_id) DO UPDATE SET
                    price=excluded.price, created_at=excluded.created_at,
                    member_ids=excluded.member_ids, atr=excluded.atr,
                    normalized_width=excluded.normalized_width,
                    cluster_strength=excluded.cluster_strength
                """,
                [self._cluster_row(cluster) for cluster in report.clusters],
            )

    def ranked(self, limit: int | None = None) -> list[LiquidityLevel]:
        query = "SELECT * FROM liquidity_levels WHERE is_active = 1 ORDER BY liquidity_score DESC, created_at, liquidity_id"
        params: tuple = ()
        if limit is not None:
            query += " LIMIT ?"
            params = (limit,)
        rows = self.connection.execute(query, params).fetchall()
        return [self._to_level(row) for row in rows]

    @staticmethod
    def _level_row(level: LiquidityLevel) -> tuple:
        return (
            level.liquidity_id, level.symbol, level.timeframe, level.liquidity_type.value,
            level.price, level.created_at.isoformat(), level.knowable_at.isoformat(),
            json.dumps(level.source_swing_ids), level.strength, level.freshness_factor,
            level.cluster_strength, level.liquidity_score, level.cluster_id,
            int(level.is_active), level.status.value,
        )

    @staticmethod
    def _cluster_row(cluster: LiquidityCluster) -> tuple:
        return (
            cluster.cluster_id, cluster.side, cluster.price, cluster.created_at.isoformat(),
            json.dumps(cluster.member_ids), cluster.atr, cluster.normalized_width,
            cluster.cluster_strength,
        )

    @staticmethod
    def _to_level(row) -> LiquidityLevel:
        created_at = datetime.fromisoformat(row["created_at"])
        confirmed_raw = row["confirmed_at"] if "confirmed_at" in row.keys() else None
        status_raw = row["status"] if "status" in row.keys() and row["status"] else "ACTIVE"
        return LiquidityLevel(
            liquidity_id=row["liquidity_id"], symbol=row["symbol"], timeframe=row["timeframe"],
            liquidity_type=LiquidityType(row["liquidity_type"]), price=row["price"],
            created_at=created_at,
            confirmed_at=created_at if confirmed_raw is None else datetime.fromisoformat(confirmed_raw),
            source_swing_ids=tuple(json.loads(row["source_swing_ids"])),
            strength=row["strength"], freshness_factor=row["freshness_factor"],
            cluster_strength=row["cluster_strength"], liquidity_score=row["liquidity_score"],
            cluster_id=row["cluster_id"], is_active=bool(row["is_active"]),
            status=LiquidityStatus(status_raw),
        )
