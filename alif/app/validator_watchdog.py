"""Bound the research replay when a native MT5 call becomes unresponsive."""

from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys


@dataclass(frozen=True, slots=True)
class WorkerOutput:
    stdout: str
    stderr: str


class ValidatorReplayError(RuntimeError):
    """A bounded worker did not produce a valid research replay."""


def run_validator_worker(
    *,
    timeout_seconds: int = 60,
    attempts: int = 2,
    working_directory: Path | None = None,
) -> WorkerOutput:
    """Run the complete replay out-of-process so a native MT5 hang is killable.

    The worker receives no execution arguments and only runs ``app.main --worker``.
    A retry starts a fresh Python/MT5 session; it does not reuse a stuck native
    connection.
    """
    if timeout_seconds < 1:
        raise ValueError("timeout_seconds must be positive.")
    if attempts < 1:
        raise ValueError("attempts must be at least one.")
    command = [sys.executable, "-m", "app.main", "--worker"]
    messages: list[str] = []
    for attempt in range(1, attempts + 1):
        try:
            result = subprocess.run(
                command,
                cwd=working_directory,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            messages.append(
                f"attempt {attempt}/{attempts} timed out after {timeout_seconds}s"
                f"{_trailing_output(error.stdout, error.stderr)}"
            )
            continue
        if result.returncode == 0:
            return WorkerOutput(result.stdout, result.stderr)
        messages.append(
            f"attempt {attempt}/{attempts} exited with code {result.returncode}"
            f"{_trailing_output(result.stdout, result.stderr)}"
        )
    raise ValidatorReplayError("ALIF validator replay failed: " + "; ".join(messages))


def _trailing_output(stdout: str | bytes | None, stderr: str | bytes | None) -> str:
    def decode(value: str | bytes | None) -> str:
        return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")

    combined = (decode(stdout) + "\n" + decode(stderr)).strip()
    if not combined:
        return ""
    return f"; trailing output: {combined[-800:]}"
