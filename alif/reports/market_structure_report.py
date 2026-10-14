from collections import Counter
from collections.abc import Sequence

from domain.confluence import ConfluenceZone
from domain.fvg import FairValueGapLifecycle
from domain.order_block import OrderBlockLifecycle


class MarketStructureReport:
    """Render descriptive price-structure research without suggesting a trade."""

    def render(
        self,
        order_blocks: Sequence[OrderBlockLifecycle],
        fair_value_gaps: Sequence[FairValueGapLifecycle],
        confluence_zones: Sequence[ConfluenceZone],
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
        if not confluence_zones:
            return "\n".join(lines + ["active_confluence_zones=0"])

        lines.append(f"active_confluence_zones={len(confluence_zones)}")
        lines.append("direction  lower      upper      first-confirmed (UTC)")
        for zone in sorted(confluence_zones, key=lambda item: (item.first_confirmed_at, item.zone_id), reverse=True)[:limit]:
            lines.append(
                f"{zone.direction.value:<10} {zone.lower:>9.2f} {zone.upper:>9.2f} {zone.first_confirmed_at.isoformat()}"
            )
        lines.append("Research description only; this section does not create a trade signal.")
        return "\n".join(lines)

    @staticmethod
    def _counts(counts: Counter[str], *names: str) -> str:
        return " ".join(f"{name.lower()}={counts[name]}" for name in names)
