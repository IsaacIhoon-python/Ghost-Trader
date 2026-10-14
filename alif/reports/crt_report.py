from collections.abc import Sequence

from domain.crt import CRTSetup


class CRTSetupReport:
    def render(self, setups: Sequence[CRTSetup]) -> str:
        lines = ["CRT RESEARCH SETUPS", "=" * 86]
        if not setups:
            return "\n".join(lines + ["No confirmed CRT setup in the supplied completed-candle window."])
        lines.append("status       direction  entry      stop       target     detected (UTC)")
        for setup in setups:
            lines.append(
                f"{setup.status.value:<12} {setup.direction.value:<10} {setup.entry_price:>9.2f} "
                f"{setup.stop_loss:>9.2f} {setup.target_price:>9.2f} {setup.detected_at.isoformat()}"
            )
        return "\n".join(lines)
