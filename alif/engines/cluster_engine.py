from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from hashlib import sha256

from domain.liquidity import LiquidityLevel
from domain.liquidity_cluster import LiquidityCluster


class ClusterEngine:
    def cluster(
        self,
        levels: list[LiquidityLevel],
        atr: float,
        distance_atr: float = 0.25,
        atr_at: Callable[[datetime], float | None] | None = None,
    ) -> tuple[list[LiquidityLevel], list[LiquidityCluster]]:
        if distance_atr <= 0 or (atr_at is None and atr <= 0):
            return levels, []
        grouped: dict[str, list[LiquidityLevel]] = {"HIGH": [], "LOW": []}
        for level in levels:
            grouped[level.side].append(level)
        clustered: dict[str, LiquidityLevel] = {level.liquidity_id: level for level in levels}
        clusters: list[LiquidityCluster] = []
        for side, side_levels in grouped.items():
            bucket: list[LiquidityLevel] = []
            for level in sorted(side_levels, key=lambda item: (item.price, item.liquidity_id)):
                if bucket:
                    ref_time = max(bucket[-1].knowable_at, level.knowable_at)
                    causal_atr = atr if atr_at is None else atr_at(ref_time)
                    if causal_atr is None or causal_atr <= 0 or level.price - bucket[-1].price > causal_atr * distance_atr:
                        self._finalize(bucket, side, atr, atr_at, clustered, clusters)
                        bucket = []
                bucket.append(level)
            self._finalize(bucket, side, atr, atr_at, clustered, clusters)
        return list(clustered.values()), clusters

    @staticmethod
    def _finalize(bucket, side, atr, atr_at, levels_by_id, clusters):
        if len(bucket) < 2:
            return
        created_at = max(item.knowable_at for item in bucket)
        bucket_atr = atr if atr_at is None else atr_at(created_at)
        if bucket_atr is None or bucket_atr <= 0:
            return
        member_ids = tuple(sorted(item.liquidity_id for item in bucket))
        price = sum(item.price for item in bucket) / len(bucket)
        width = (bucket[-1].price - bucket[0].price) / bucket_atr
        strength = len(bucket) * sum(item.strength for item in bucket) / len(bucket)
        raw = f"{side}|{'|'.join(member_ids)}"
        cluster_id = sha256(raw.encode()).hexdigest()[:24]
        cluster = LiquidityCluster(
            cluster_id=cluster_id,
            side=side,
            price=price,
            created_at=created_at,
            member_ids=member_ids,
            atr=bucket_atr,
            normalized_width=width,
            cluster_strength=strength,
        )
        clusters.append(cluster)
        for member in bucket:
            levels_by_id[member.liquidity_id] = replace(
                member, cluster_id=cluster_id, cluster_strength=strength
            )
