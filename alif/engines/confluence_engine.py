from hashlib import sha256

from domain.confluence import ConfluenceZone
from domain.fvg import FairValueGap
from domain.order_block import OrderBlock


class ConfluenceEngine:
    """Create deterministic, descriptive overlaps; it emits no trade signals."""

    @staticmethod
    def find(order_blocks: list[OrderBlock], gaps: list[FairValueGap]) -> list[ConfluenceZone]:
        zones: list[ConfluenceZone] = []
        for block in order_blocks:
            for gap in gaps:
                if block.direction is not gap.direction:
                    continue
                lower, upper = max(block.lower, gap.lower), min(block.upper, gap.upper)
                if lower >= upper:
                    continue
                zones.append(ConfluenceEngine._build(block, gap, lower, upper))
        return sorted(zones, key=lambda zone: (zone.first_confirmed_at, zone.zone_id))

    @staticmethod
    def _build(block: OrderBlock, gap: FairValueGap, lower: float, upper: float) -> ConfluenceZone:
        confirmed_at = max(block.confirmed_at, gap.formed_at)
        raw = "|".join((block.order_block_id, gap.formed_at.isoformat(), f"{lower:.10f}", f"{upper:.10f}"))
        return ConfluenceZone(
            zone_id=sha256(raw.encode("utf-8")).hexdigest()[:24],
            direction=block.direction,
            lower=lower,
            upper=upper,
            first_confirmed_at=confirmed_at,
            order_block_id=block.order_block_id,
            fvg_source_index=gap.source_index,
        )
