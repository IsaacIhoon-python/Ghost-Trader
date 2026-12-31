"""Bound the research replay when a native MT5 call becomes unresponsive."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class WorkerOutput:
    stdout: str
    stderr: str


class ValidatorReplayError(RuntimeError):
    """A bounded worker did not produce a valid research replay."""


class ValidatorAlreadyRunning(RuntimeError):
    """A second validator was refused while another run owns the replay lock."""


class ValidatorRunLock:
    """An atomic, cross-process guard for the outer validator process.

    The worker itself deliberately does not take this lock: it is launched by the
    outer process for each bounded attempt.  This prevents overlapping scheduled
    or manual validator runs while still permitting a watchdog retry.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._token = str(uuid4())
        self._acquired = False

    def __enter__(self) -> "ValidatorRunLock":
        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._create()
        except FileExistsError:
            if self._stale_owner_is_gone():
                try:
                    self._path.unlink()
                except FileNotFoundError:
                    pass
                try:
                    self._create()
                except FileExistsError as error:
                    raise ValidatorAlreadyRunning(self._message()) from error
            else:
                raise ValidatorAlreadyRunning(self._message())
        self._acquired = True
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._acquired:
            try:
                self._path.unlink()
            except FileNotFoundError:
                pass
            self._acquired = False

    def _create(self) -> None:
        descriptor = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        try:
            payload = {
                "pid": os.getpid(),
                "token": self._token,
            }
            os.write(descriptor, json.dumps(payload).encode("utf-8"))
        finally:
            os.close(descriptor)

    def _stale_owner_is_gone(self) -> bool:
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
            pid = int(payload["pid"])
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            return False
        return not _pid_is_running(pid)

    def _message(self) -> str:
        return f"ALIF validator is already running (lock: {self._path})."


def _pid_is_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def run_validator_worker(
    *,
    timeout_seconds: int = 180,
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
        if _is_non_retryable_ipc_error(result.stdout, result.stderr):
            break
    raise ValidatorReplayError("ALIF validator replay failed: " + "; ".join(messages))


def _is_non_retryable_ipc_error(stdout: str | None, stderr: str | None) -> bool:
    """Fail fast on deterministic MT5 IPC failures (e.g., sandboxed pipe block)."""
    combined = f"{stdout or ''}\n{stderr or ''}"
    return "IPC initialize failed" in combined or "(-10003," in combined


def _trailing_output(stdout: str | bytes | None, stderr: str | bytes | None) -> str:
    def decode(value: str | bytes | None) -> str:
        return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")

    combined = (decode(stdout) + "\n" + decode(stderr)).strip()
    if not combined:
        return ""
    return f"; trailing output: {combined[-800:]}"
