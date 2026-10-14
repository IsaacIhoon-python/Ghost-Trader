from collections.abc import Sequence

from domain.account_profile import AccountProfile


class AccountProfileReport:
    def render(self, profiles: Sequence[AccountProfile]) -> str:
        lines = ["ACCOUNT AUTHORIZATION", "=" * 86]
        if not profiles:
            return "\n".join(lines + ["No account profiles configured. Passwords are never stored by ALIF."])
        lines.append("profile                 account     mode         expires (UTC)             symbols")
        for profile in profiles:
            masked = self._mask_login(profile.account_login)
            lines.append(
                f"{profile.profile_id:<23} {masked:<11} {profile.mode.value:<12} "
                f"{profile.authorization_expires_at.isoformat():<25} {','.join(profile.allowed_symbols)}"
            )
        lines.append("All profiles are deny-by-default: this build has no order-routing implementation.")
        return "\n".join(lines)

    @staticmethod
    def _mask_login(login: int) -> str:
        text = str(login)
        return "*" * max(len(text) - 4, 0) + text[-4:]
