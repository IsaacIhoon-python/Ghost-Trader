from pathlib import Path
import subprocess

import pytest

from app.validator_watchdog import (
    ValidatorAlreadyRunning,
    ValidatorReplayError,
    ValidatorRunLock,
    run_validator_worker,
)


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


def test_run_lock_refuses_an_overlapping_validator(tmp_path: Path) -> None:
    lock_path = tmp_path / "validator.lock"

    with ValidatorRunLock(lock_path):
        with pytest.raises(ValidatorAlreadyRunning, match="already running"):
            with ValidatorRunLock(lock_path):
                pass

    assert not lock_path.exists()


def test_run_lock_recovers_a_lock_owned_by_a_dead_process(tmp_path: Path) -> None:
    lock_path = tmp_path / "validator.lock"
    lock_path.write_text('{"pid": -1}', encoding="utf-8")

    with ValidatorRunLock(lock_path):
        assert lock_path.exists()

    assert not lock_path.exists()


def test_watchdog_fails_fast_on_mt5_ipc_error_without_retrying(monkeypatch) -> None:
    calls = []

    def run(*args, **kwargs):
        calls.append(1)
        return subprocess.CompletedProcess(
            ["python"],
            1,
            "",
            'RuntimeError: Failed to initialize MT5: (-10003, "IPC initialize failed, Pipe server didn\'t answer in 60 sec")',
        )

    monkeypatch.setattr("app.validator_watchdog.subprocess.run", run)

    with pytest.raises(ValidatorReplayError, match="IPC initialize failed"):
        run_validator_worker(timeout_seconds=10, attempts=2)

    assert len(calls) == 1
