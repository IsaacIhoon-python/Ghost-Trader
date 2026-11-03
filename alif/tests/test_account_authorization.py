from datetime import datetime, timezone

import pytest

from domain.account_profile import AccountIdentity, AccountMode, AccountProfile
from engines.account_authorization_engine import AccountAuthorizationEngine
from infrastructure.database.database import Database
from repositories.account_profile_repository import AccountProfileRepository
from reports.account_profile_report import AccountProfileReport
from research.authorization_lease import add_calendar_months


STAMP = datetime(2026, 1, 31, tzinfo=timezone.utc)


def profile(mode: AccountMode = AccountMode.SIGNAL_ONLY) -> AccountProfile:
    return AccountProfile(
        "deriv-demo", 12345678, "Deriv-Demo", "C:/MT5/terminal64.exe", ("XAUUSD",), mode,
        STAMP, add_calendar_months(STAMP, 1), STAMP,
    )


def test_calendar_lease_clamps_to_last_valid_day_and_enforces_one_to_twelve_months() -> None:
    assert add_calendar_months(STAMP, 1) == datetime(2026, 2, 28, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match="1 and 12"):
        add_calendar_months(STAMP, 13)


def test_authorization_engine_never_allows_order_routing() -> None:
    authorization = AccountAuthorizationEngine().evaluate(
        profile(), AccountIdentity(12345678, "Deriv-Demo"), "XAUUSD", STAMP
    )

    assert authorization.account_matches
    assert authorization.symbol_allowed
    assert authorization.active
    assert not authorization.order_routing_allowed
    assert "Signal-only" in authorization.reason


def test_authorization_rejects_mismatched_account_and_expired_lease() -> None:
    engine = AccountAuthorizationEngine()
    mismatch = engine.evaluate(profile(), AccountIdentity(999, "Deriv-Demo"), "XAUUSD", STAMP)
    expired = engine.evaluate(profile(), AccountIdentity(12345678, "Deriv-Demo"), "XAUUSD", add_calendar_months(STAMP, 1))

    assert not mismatch.account_matches
    assert not expired.active


def test_profile_repository_is_password_free_and_masks_login_in_report() -> None:
    database = Database(":memory:")
    database.connect()
    database.initialize()
    repository = AccountProfileRepository(database.connection)
    repository.save(profile())

    assert repository.list_all() == [profile()]
    report = AccountProfileReport().render(repository.list_all())
    assert "****5678" in report
    assert "Password" not in database.connection.execute("SELECT sql FROM sqlite_master WHERE name = 'account_profiles'").fetchone()[0]


def test_execution_profile_is_metadata_only_until_the_separate_global_gate_passes() -> None:
    authorization = AccountAuthorizationEngine().evaluate(
        profile(AccountMode.EXECUTION), AccountIdentity(12345678, "Deriv-Demo"), "XAUUSD", STAMP
    )

    assert not authorization.order_routing_allowed
    assert "reserved" in authorization.reason
