from datetime import datetime, timezone

from domain.enums import TradeDirection
from domain.fvg import FairValueGap
from domain.order_block import OrderBlock
from engines.confluence_engine import ConfluenceEngine


STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


def order_block(direction: TradeDirection, lower: float, upper: float) -> OrderBlock:
    return OrderBlock("block-1", direction, lower, upper, STAMP, STAMP, 1, 2)


def gap(direction: TradeDirection, lower: float, upper: float) -> FairValueGap:
    return FairValueGap(direction, lower, upper, STAMP, 3)


def test_creates_same_direction_intersection_with_stable_id() -> None:
    block = order_block(TradeDirection.LONG, 100, 105)
    fair_value_gap = gap(TradeDirection.LONG, 103, 108)

    first = ConfluenceEngine.find([block], [fair_value_gap])
    second = ConfluenceEngine.find([block], [fair_value_gap])

    assert len(first) == 1
    assert first[0].direction is TradeDirection.LONG
    assert (first[0].lower, first[0].upper) == (103, 105)
    assert first[0].zone_id == second[0].zone_id


def test_excludes_non_overlapping_or_opposite_direction_zones() -> None:
    block = order_block(TradeDirection.LONG, 100, 105)

    zones = ConfluenceEngine.find(
        [block],
        [gap(TradeDirection.LONG, 106, 108), gap(TradeDirection.SHORT, 101, 104)],
    )

    assert zones == []
