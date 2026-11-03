from domain.account_profile import AccountMode, AccountProfile
from domain.execution import ExecutionBlocked, ExecutionPermit


class DemoExecutionTestEngine:
    """Additional gate for a future demo-account smoke test.

    It does not submit anything.  A real test still needs the execution gate,
    an unhalted kill switch, a current per-order confirmation, and an operator
    to invoke the dormant router.
    """

    def require_demo_ready(self, profile: AccountProfile, permit: ExecutionPermit) -> None:
        if profile.mode is not AccountMode.EXECUTION:
            raise ExecutionBlocked("Demo execution testing requires an execution-mode profile.")
        if "demo" not in profile.server.lower():
            raise ExecutionBlocked("Demo execution testing is limited to a demo MT5 server.")
        if not permit.allowed:
            raise ExecutionBlocked(permit.reason)
