from domain.candle_archive import CandleArchiveCoverage, CandleArchiveIngest


class CandleArchiveReport:
    def render(self, ingest: CandleArchiveIngest, coverage: CandleArchiveCoverage) -> str:
        return "\n".join((
            "LOCAL COMPLETED-CANDLE ARCHIVE",
            "=" * 86,
            f"latest_mt5_download=received:{ingest.received_count} inserted:{ingest.inserted_count} "
            f"already_archived:{ingest.already_archived_count} revisions_detected:{ingest.revision_count}",
            f"permanent_coverage={coverage.first_completed_at.isoformat()} to {coverage.latest_completed_at.isoformat()} "
            f"stored_candles={coverage.candle_count} stored_revisions={coverage.revision_count}",
            "First-seen completed candles are immutable; broker changes are retained as reviewable revisions.",
        ))
