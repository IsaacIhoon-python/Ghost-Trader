from datetime import datetime, timezone

from domain.account_profile import AccountAuthorization, AccountIdentity, AccountMode, AccountProfile


class AccountAuthorizationEngine:
    """Account and lease checks. Order routing is intentionally unavailable."""

    def evaluate(
        self,
        profile: AccountProfile,
        identity: AccountIdentity,
        symbol: str,
        now: datetime | None = None,
    ) -> AccountAuthorization:
        observed_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        account_matches = (profile.account_login, profile.server) == (identity.login, identity.server)
        symbol_allowed = symbol in profile.allowed_symbols
        active = profile.authorization_started_at <= observed_at < profile.authorization_expires_at
        if not account_matches:
            reason = "Connected MT5 account does not match the selected profile."
        elif not symbol_allowed:
            reason = f"{symbol} is not allowed by the selected profile."
        elif not active:
            reason = "The account authorization lease is inactive or expired."
        elif profile.mode is AccountMode.RESEARCH:
            reason = "Research mode cannot create a signal or an order."
        elif profile.mode is AccountMode.SIGNAL_ONLY:
            reason = "Signal-only mode cannot create an order."
        else:
            reason = "Execution mode is a reserved profile state; order routing is not installed."
        return AccountAuthorization(profile.profile_id, account_matches, symbol_allowed, active, False, reason)
