from pathlib import Path
import subprocess

import pytest

from app.validator_watchdog import ValidatorReplayError, run_validator_worker


def completed(stdout: str = "report", stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(["python"], 0, stdout, stderr)


def test_watchdog_returns_worker_output_on_success(monkeypatch) -> None:
    monkeypatch.setattr("app.validator_watchdog.subprocess.run", lambda *args, **kwargs: completed("ok", "log"))

    output = run_validator_worker(timeout_seconds=10, attempts=1, working_directory=Path("."))

    assert output.stdout == "ok"
    assert output.stderr == "log"


def test_watchdog_retries_after_native_worker_timeout(monkeypatch) -> None:
    calls = []

    def run(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(args[0], kwargs["timeout"], output="started")
        return completed("recovered")

    monkeypatch.setattr("app.validator_watchdog.subprocess.run", run)

    output = run_validator_worker(timeout_seconds=10, attempts=2)

    assert output.stdout == "recovered"
    assert len(calls) == 2


def test_watchdog_reports_bounded_failure_after_all_attempts(monkeypatch) -> None:
    def run(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"], output="started")

    monkeypatch.setattr("app.validator_watchdog.subprocess.run", run)

    with pytest.raises(ValidatorReplayError, match="timed out after 3s"):
        run_validator_worker(timeout_seconds=3, attempts=2)
