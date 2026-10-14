"""Local, password-free account profile management for future signal-only use."""

import argparse
from datetime import datetime, timezone

from app.bootstrap import Bootstrap
from domain.account_profile import AccountMode, AccountProfile
from repositories.account_profile_repository import AccountProfileRepository
from reports.account_profile_report import AccountProfileReport
from research.authorization_lease import add_calendar_months


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage non-executing ALIF account profiles.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--profile-id", required=True)
    create.add_argument("--login", required=True, type=int)
    create.add_argument("--server", required=True)
    create.add_argument("--terminal-path", required=True)
    create.add_argument("--symbol", action="append", default=["XAUUSD"])
    create.add_argument("--duration-months", required=True, type=int)
    create.add_argument("--mode", choices=("research", "signal-only"), default="research")
    commands.add_parser("list")
    args = parser.parse_args()

    bootstrap = Bootstrap()
    try:
        bootstrap.initialize()
        repository = AccountProfileRepository(bootstrap.database.connection)
        if args.command == "create":
            now = datetime.now(timezone.utc)
            mode = AccountMode.RESEARCH if args.mode == "research" else AccountMode.SIGNAL_ONLY
            profile = AccountProfile(
                args.profile_id, args.login, args.server, args.terminal_path, tuple(dict.fromkeys(args.symbol)), mode,
                now, add_calendar_months(now, args.duration_months), now,
            )
            repository.save(profile)
        print(AccountProfileReport().render(repository.list_all()))
    finally:
        if bootstrap.database:
            bootstrap.database.close()


if __name__ == "__main__":
    main()
