from collections import Counter
from collections.abc import Sequence

from domain.liquidity_event import LiquidityEvent


class EventStudyReport:
    def render(self, events: Sequence[LiquidityEvent]) -> str:
        lines = ["LIQUIDITY EVENT STUDY", "=" * 86]
        if not events:
            return "\n".join(lines + ["No completed sweep events in the supplied research window."])
        counts = Counter(event.outcome_status.value for event in events)
        lines.append(f"observations={len(events)}  outcomes={dict(sorted(counts.items()))}")
        lines.append("outcome       direction  MFE       MAE       first-known (UTC)")
        for event in events[:20]:
            lines.append(
                f"{event.outcome_status.value:<13} {event.direction.value:<10} {event.mfe:>8.2f} "
                f"{event.mae:>8.2f} {event.first_known_at.isoformat()}"
            )
        return "\n".join(lines)
