from domain.pattern_observation import PatternCell, PatternObservationSnapshot


class PatternObserverReport:
    """A deliberately non-prescriptive report of historical completed candles."""

    def render(self, snapshot: PatternObservationSnapshot, min_observations: int = 30) -> str:
        if min_observations < 1:
            raise ValueError("min_observations must be at least one.")
        eligible = [cell for cell in snapshot.cells if cell.observations >= min_observations]
        ranked = sorted(
            eligible,
            key=lambda cell: (abs(cell.directional_balance), cell.observations),
            reverse=True,
        )[:12]
        lines = [
            "DESCRIPTIVE XAUUSD PATTERN OBSERVER",
            "=" * 86,
            f"window={snapshot.input_started_at.isoformat()} to {snapshot.as_of.isoformat()} "
            f"completed_candles={snapshot.input_candle_count}",
            f"data=fresh:{snapshot.data_fresh} gaps:{snapshot.data_gap_count} cells:{len(snapshot.cells)} "
            f"minimum_cell_observations={min_observations}",
            "UTC session     weekday    volatility observations  balance  avg-range/ATR  avg-body/ATR",
        ]
        if not ranked:
            lines.append("No session/weekday/volatility cell has enough observations yet.")
        else:
            for cell in ranked:
                lines.append(self._line(cell))
        lines.append(
            "Descriptive historical evidence only: no trade signal, prediction, validation result, or order action."
        )
        return "\n".join(lines)

    @staticmethod
    def _line(cell: PatternCell) -> str:
        return (
            f"{cell.utc_session:<15} {cell.weekday:<10} {cell.volatility_state:<10} "
            f"{cell.observations:>12} {cell.directional_balance:>8.3f} "
            f"{cell.mean_normalized_range:>14.3f} {cell.mean_normalized_body:>13.3f}"
        )
