from domain.research_snapshot import ResearchSnapshot


class ResearchSnapshotReport:
    def render(self, snapshot: ResearchSnapshot) -> str:
        oos = "n/a" if snapshot.oos_closed_trades is None else str(snapshot.oos_closed_trades)
        expectancy = "n/a" if snapshot.oos_expectancy is None else f"{snapshot.oos_expectancy:.2f}"
        verdict = "n/a" if snapshot.validation_passed is None else ("PASS" if snapshot.validation_passed else "NOT VALIDATED")
        return "\n".join(
            (
                "RESEARCH SNAPSHOT",
                "=" * 86,
                f"id={snapshot.snapshot_id} as-of={snapshot.as_of.isoformat()} input_candles={snapshot.input_candle_count}",
                f"data=fresh:{snapshot.data_fresh} gaps:{snapshot.data_gap_count} liquidity:{snapshot.liquidity_level_count} "
                f"crt:{snapshot.crt_setup_count} events:{snapshot.event_count}",
                f"forward_oos_closed={oos} expectancy={expectancy} verdict={verdict}",
                "Saved idempotently in SQLite; observation only.",
            )
        )
