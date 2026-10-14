from dataclasses import dataclass

from domain.liquidity import LiquidityLevel
from domain.liquidity_cluster import LiquidityCluster


@dataclass(frozen=True, slots=True)
class LiquidityReport:
    levels: tuple[LiquidityLevel, ...]
    clusters: tuple[LiquidityCluster, ...]

    @property
    def ranked_levels(self) -> tuple[LiquidityLevel, ...]:
        return tuple(
            sorted(
                self.levels,
                key=lambda level: (-level.liquidity_score, level.created_at, level.liquidity_id),
            )
        )
