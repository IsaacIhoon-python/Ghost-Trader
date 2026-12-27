from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ExecutionRiskPolicy:
    """Draft limits for a future executor; not read by the research command."""

    risk_per_trade: float = 0.0025
    daily_loss_limit: float = 0.01
    max_open_positions: int = 1
    max_spread_points: float | None = None
    max_open_risk: float = 0.01

    def __post_init__(self) -> None:
        if (
            not 0 < self.risk_per_trade <= 1
            or not 0 < self.daily_loss_limit <= 1
            or not 0 < self.max_open_risk <= 1
        ):
            raise ValueError("Risk limits must be fractions strictly between zero and one.")
        if self.max_open_positions < 1:
            raise ValueError("Maximum open positions must be positive.")
        if self.max_spread_points is not None and self.max_spread_points < 0:
            raise ValueError("Maximum spread cannot be negative.")


@dataclass(frozen=True, slots=True)
class AccountRiskSnapshot:
    equity: float
    daily_start_equity: float
    realized_pnl_today: float
    open_positions: int
    spread_points: float | None
    open_risk_cash: float = 0.0


@dataclass(frozen=True, slots=True)
class RiskDecision:
    allowed: bool
    volume: float | None
    maximum_loss: float | None
    reason: str


@dataclass(frozen=True, slots=True)
class ExecutionAuditRecord:
    audit_id: str
    occurred_at: datetime
    setup_id: str
    event_type: str
    detail: str
    broker_ticket: int | None = None


@dataclass(frozen=True, slots=True)
class BrokerReconciliation:
    """Read-only comparison of a known ALIF setup with broker state."""

    setup_id: str
    open_position_tickets: tuple[int, ...]
    pending_order_tickets: tuple[int, ...]

    @property
    def matched(self) -> bool:
        return bool(self.open_position_tickets or self.pending_order_tickets)
