from datetime import datetime, timezone

from domain.account_profile import AccountIdentity, AccountMode, AccountProfile
from domain.execution import ExecutionPermit
from domain.research_snapshot import ResearchSnapshot
from engines.account_authorization_engine import AccountAuthorizationEngine


class ExecutionGateEngine:
    """Default-deny gate for a future, separately activated order router."""

    def __init__(self, enabled: bool, experiment_id: str) -> None:
        self.enabled = enabled
        self.experiment_id = experiment_id
        self.authorization = AccountAuthorizationEngine()

    def evaluate(
        self,
        profile: AccountProfile | None,
        identity: AccountIdentity | None,
        symbol: str,
        snapshot: ResearchSnapshot | None,
        now: datetime | None = None,
    ) -> ExecutionPermit:
        issued_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if not self.enabled:
            return self._deny(profile, snapshot, issued_at, "Global execution is disabled by configuration.")
        if profile is None or identity is None:
            return self._deny(profile, snapshot, issued_at, "An execution profile and connected account are required.")
        authorization = self.authorization.evaluate(profile, identity, symbol, issued_at)
        if not authorization.account_matches or not authorization.symbol_allowed or not authorization.active:
            return self._deny(profile, snapshot, issued_at, authorization.reason)
        if profile.mode is not AccountMode.EXECUTION:
            return self._deny(profile, snapshot, issued_at, "The selected account profile is not in execution mode.")
        if snapshot is None:
            return self._deny(profile, snapshot, issued_at, "No current forward-validation snapshot is available.")
        if not snapshot.data_fresh:
            return self._deny(profile, snapshot, issued_at, "The latest market-data snapshot is stale.")
        if snapshot.validation_passed is not True:
            return self._deny(profile, snapshot, issued_at, "The locked forward OOS validation gate has not passed.")
        return ExecutionPermit(
            True, profile.profile_id, self.experiment_id, snapshot.snapshot_id, issued_at,
            "Execution gate passed; a separate immediate order confirmation is still required.",
        )

    def _deny(
        self,
        profile: AccountProfile | None,
        snapshot: ResearchSnapshot | None,
        issued_at: datetime,
        reason: str,
    ) -> ExecutionPermit:
        return ExecutionPermit(
            False,
            None if profile is None else profile.profile_id,
            self.experiment_id,
            None if snapshot is None else snapshot.snapshot_id,
            issued_at,
            reason,
        )
