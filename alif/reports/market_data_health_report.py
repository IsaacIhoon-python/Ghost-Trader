from domain.data_health import DataGapKind, MarketDataHealth


class MarketDataHealthReport:
    """Render input diagnostics separately from research or trade results."""

    def render(self, health: MarketDataHealth) -> str:
        lines = ["MARKET DATA HEALTH", "=" * 86]
        lines.append(f"symbol={health.symbol} timeframe={health.timeframe} completed_candles={health.candle_count}")
        lines.append(f"window={health.first_completed_at.isoformat()} to {health.latest_completed_at.isoformat()}")
        if health.future_dated:
            lines.append(
                f"freshness=FUTURE-DATED (latest completed candle is {-health.data_age} ahead of host UTC)"
            )
        else:
            lines.append(
                f"latest_candle_age={health.data_age} freshness={'FRESH' if health.fresh else 'STALE'} "
                f"(threshold={health.expected_interval * 3})"
            )
        if health.continuity_ok:
            lines.append("continuity=OK (no gaps within the downloaded candle window)")
        else:
            largest = max(health.gaps, key=lambda gap: gap.missing_bars)
            weekend = sum(gap.kind is DataGapKind.WEEKEND for gap in health.gaps)
            recurring = sum(gap.kind is DataGapKind.RECURRING for gap in health.gaps)
            lines.append(
                f"continuity=GAPS ({len(health.gaps)}; largest={largest.missing_bars} bars "
                f"between {largest.after.isoformat()} and {largest.before.isoformat()})"
            )
            lines.append(
                f"gap_classification=weekend:{weekend} recurring:{recurring} unexpected:{health.unexpected_gap_count}"
            )
        lines.append(
            "Input diagnostics only; classifications are inferred from the downloaded history, not a broker market calendar."
        )
        return "\n".join(lines)
