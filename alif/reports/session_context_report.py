from domain.session_context import SessionContext


class SessionContextReport:
    def render(self, context: SessionContext) -> str:
        lines = ["SESSION / KILL-ZONE CONTEXT", "=" * 86, f"as-of (UTC)={context.as_of.isoformat()}"]
        lines.append("window                    local time                 state")
        for window in context.windows:
            state = "ACTIVE" if window.active else "inactive"
            lines.append(
                f"{window.name:<25} {window.local_time.isoformat()} "
                f"[{window.start_hour:02d}:00-{window.end_hour:02d}:00) {state}"
            )
        lines.append("Configured research context only; this section does not create a trade signal.")
        return "\n".join(lines)
