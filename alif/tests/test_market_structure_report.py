from datetime import datetime, timezone

from domain.confluence import ConfluenceZone
from domain.enums import FairValueGapStatus, OrderBlockStatus, TradeDirection
from domain.fvg import FairValueGap, FairValueGapLifecycle
from domain.order_block import OrderBlock, OrderBlockLifecycle
from domain.structure_freshness import StructureFreshness
from reports.market_structure_report import MarketStructureReport


STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_renders_lifecycle_counts_and_active_confluence_without_trade_language() -> None:
    block = OrderBlock("block", TradeDirection.LONG, 100, 105, STAMP, STAMP, 1, 2)
    gap = FairValueGap(TradeDirection.LONG, 103, 107, STAMP, 3)
    zone = ConfluenceZone("zone", TradeDirection.LONG, 103, 105, STAMP, "block", 3)

    report = MarketStructureReport().render(
        [OrderBlockLifecycle(block, OrderBlockStatus.ACTIVE, None)],
        [FairValueGapLifecycle(gap, FairValueGapStatus.ACTIVE, None)],
        [zone],
        [StructureFreshness("block", "ORDER_BLOCK", 1, 0.9, False)],
        [StructureFreshness(gap.fvg_id, "FVG", 1, 0.9, False)],
        [StructureFreshness("zone", "CONFLUENCE", 1, 0.9, False)],
    )

    assert "order_blocks=1 active=1 mitigated=0 invalidated=0" in report
    assert "fair_value_gaps=1 active=1 partially_filled=0 filled=0" in report
    assert "active_confluence_zones=1" in report
    assert "does not create a trade signal" in report
