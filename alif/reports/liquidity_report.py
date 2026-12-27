from domain.liquidity_report import LiquidityReport


class RankedLiquidityReport:
    def render(self, report: LiquidityReport, limit: int = 20) -> str:
        lines = ["RANKED LIQUIDITY MAP", "=" * 86]
        lines.append("rank  type         price       score    fresh    cluster  status   confirmed (UTC)")
        for rank, level in enumerate(report.ranked_levels[:limit], start=1):
            lines.append(
                f"{rank:>4}  {level.liquidity_type.value:<12} {level.price:>10.2f} "
                f"{level.liquidity_score:>8.4f} {level.freshness_factor:>8.4f} "
                f"{level.cluster_strength:>8.2f} {level.status.value:<8} {level.knowable_at.isoformat()}"
            )
        return "\n".join(lines)
