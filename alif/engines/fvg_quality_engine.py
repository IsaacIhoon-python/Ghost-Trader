import math

from domain.fvg import FairValueGap, FairValueGapQuality


class FVGQualityEngine:
    """Produce a bounded, descriptive FVG size score for later experiments."""

    @staticmethod
    def assess(gap: FairValueGap, atr: float) -> FairValueGapQuality:
        if atr <= 0:
            raise ValueError("ATR must be positive when assessing an FVG.")
        width_atr = gap.width / atr
        return FairValueGapQuality(gap, width_atr, 1 - math.exp(-width_atr))
