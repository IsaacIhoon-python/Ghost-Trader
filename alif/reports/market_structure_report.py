from collections import Counter
from collections.abc import Sequence

from domain.confluence import ConfluenceZone
from domain.fvg import FairValueGapLifecycle
from domain.order_block import OrderBlockLifecycle
from domain.structure_freshness import StructureFreshness


class MarketStructureReport:
    """Render descriptive price-structure research without suggesting a trade."""

    def render(
        self,
        order_blocks: Sequence[OrderBlockLifecycle],
        fair_value_gaps: Sequence[FairValueGapLifecycle],
        confluence_zones: Sequence[ConfluenceZone],
        order_block_freshness: Sequence[StructureFreshness] = (),
        fvg_freshness: Sequence[StructureFreshness] = (),
        confluence_freshness: Sequence[StructureFreshness] = (),
        limit: int = 10,
    ) -> str:
        block_counts = Counter(item.status.value for item in order_blocks)
        gap_counts = Counter(item.status.value for item in fair_value_gaps)
        lines = ["MARKET STRUCTURE RESEARCH", "=" * 86]
        lines.append(
            "order_blocks=" + str(len(order_blocks)) + " " + self._counts(block_counts, "ACTIVE", "MITIGATED", "INVALIDATED")
        )
        lines.append(
            "fair_value_gaps="
            + str(len(fair_value_gaps))
            + " "
            + self._counts(gap_counts, "ACTIVE", "PARTIALLY_FILLED", "FILLED")
        )
        lines.append("active_order_block_freshness=" + self._summary(order_block_freshness))
        lines.append("active_fvg_freshness=" + self._summary(fvg_freshness))
        freshness_by_id = {item.source_id: item for item in confluence_freshness}
        visible_zones = [
            zone
            for zone in confluence_zones
            if (freshness := freshness_by_id.get(zone.zone_id)) is None or not freshness.expired
        ]
        if not confluence_zones:
            return "\n".join(lines + ["active_confluence_zones=0"])

        lines.append(f"active_confluence_zones={len(confluence_zones)} visible={len(visible_zones)}")
        if not visible_zones:
            return "\n".join(lines + ["No non-expired active confluence zones."])
        lines.append("direction  lower      upper      fresh    first-confirmed (UTC)")
        for zone in sorted(visible_zones, key=lambda item: (item.first_confirmed_at, item.zone_id), reverse=True)[:limit]:
            freshness = freshness_by_id.get(zone.zone_id)
            factor = "n/a" if freshness is None else f"{freshness.factor:>8.4f}"
            lines.append(
                f"{zone.direction.value:<10} {zone.lower:>9.2f} {zone.upper:>9.2f} {factor:>8} "
                f"{zone.first_confirmed_at.isoformat()}"
            )
        lines.append("Research description only; this section does not create a trade signal.")
        return "\n".join(lines)

    @staticmethod
    def _counts(counts: Counter[str], *names: str) -> str:
        return " ".join(f"{name.lower()}={counts[name]}" for name in names)

    @staticmethod
    def _summary(items: Sequence[StructureFreshness]) -> str:
        if not items:
            return "count=0"
        mean = sum(item.factor for item in items) / len(items)
        expired = sum(item.expired for item in items)
        return f"count={len(items)} mean={mean:.4f} expired={expired}"
