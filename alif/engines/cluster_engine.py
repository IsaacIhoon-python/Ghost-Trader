from dataclasses import replace
from hashlib import sha256

from domain.liquidity import LiquidityLevel
from domain.liquidity_cluster import LiquidityCluster


class ClusterEngine:
    def cluster(
        self, levels: list[LiquidityLevel], atr: float, distance_atr: float = 0.25
    ) -> tuple[list[LiquidityLevel], list[LiquidityCluster]]:
        if atr <= 0 or distance_atr <= 0:
            return levels, []
        threshold = atr * distance_atr
        grouped: dict[str, list[LiquidityLevel]] = {"HIGH": [], "LOW": []}
        for level in levels:
            grouped[level.side].append(level)
        clustered: dict[str, LiquidityLevel] = {level.liquidity_id: level for level in levels}
        clusters: list[LiquidityCluster] = []
        for side, side_levels in grouped.items():
            bucket: list[LiquidityLevel] = []
            for level in sorted(side_levels, key=lambda item: (item.price, item.liquidity_id)):
                if bucket and level.price - bucket[-1].price > threshold:
                    self._finalize(bucket, side, atr, clustered, clusters)
                    bucket = []
                bucket.append(level)
            self._finalize(bucket, side, atr, clustered, clusters)
        return list(clustered.values()), clusters

    @staticmethod
    def _finalize(bucket, side, atr, levels_by_id, clusters):
        if len(bucket) < 2:
            return
        member_ids = tuple(sorted(item.liquidity_id for item in bucket))
        price = sum(item.price for item in bucket) / len(bucket)
        width = (bucket[-1].price - bucket[0].price) / atr
        strength = len(bucket) * sum(item.strength for item in bucket) / len(bucket)
        raw = f"{side}|{'|'.join(member_ids)}"
        cluster_id = sha256(raw.encode()).hexdigest()[:24]
        cluster = LiquidityCluster(
            cluster_id=cluster_id,
            side=side,
            price=price,
            created_at=max(item.created_at for item in bucket),
            member_ids=member_ids,
            atr=atr,
            normalized_width=width,
            cluster_strength=strength,
        )
        clusters.append(cluster)
        for member in bucket:
            levels_by_id[member.liquidity_id] = replace(
                member, cluster_id=cluster_id, cluster_strength=strength
            )
