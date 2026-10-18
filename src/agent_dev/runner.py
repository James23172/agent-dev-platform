"""Task orchestration; worker claims never determine verification success."""

import os
import shutil
import sys
from pathlib import Path
from threading import Event

from agent_dev.config import ConfigurationError, RunConfig
from agent_dev.processes import run_managed
from agent_dev.tasks import TaskRecord, create_task, transition, write_json
from agent_dev.verification import snapshot_tests, verify_workspace


def fixture_path() -> Path:
    source = Path(__file__).resolve().parents[2] / "fixtures" / "shopping-repair"
    return source if source.is_dir() else Path(__file__).parent / "fixtures" / "shopping-repair"


def run_task(
    task_name: str, run_root: Path, config: RunConfig,
    worker_command: list[str] | None = None,
) -> TaskRecord:
    if task_name != "shopping-repair":
        raise ValueError("unknown task; only shopping-repair is supported")
    record = create_task(run_root, task_name)
    return execute_task(record, config, worker_command)


def execute_task(
    record: TaskRecord, config: RunConfig, worker_command: list[str] | None = None,
    cancel_event: Event | None = None,
) -> TaskRecord:
    """Execute one already-created record; HTTP and CLI retain the same task UUID."""
    if record.task_name != "shopping-repair" or record.status != "created":
        raise ValueError("expected a newly created preset task")
    report = {"task_id": record.id, "execution_kind": (
        "sdk_agent" if worker_command is None else "test_worker"
    ), "before": None, "after": None, "fixed_tests_unchanged": False}
    try:
        config.validate()
        if cancel_event is not None and cancel_event.is_set():
            transition(record, "cancelled", "user_cancelled")
            return record
        workspace = record.run_dir / "workspace"
        workspace.mkdir()
        for name in ("cart.py", "test_cart.py", "test_cart_boundaries.py", "README.md"):
            source = fixture_path() / name
            if source.is_symlink() or not source.is_file():
                raise ValueError("invalid fixture")
            shutil.copyfile(source, workspace / name)
        hashes = snapshot_tests(workspace)
        write_json(record.run_dir / "test-hashes.json", hashes)
        transition(record, "running")
        before = verify_workspace(workspace, cancel_event=cancel_event)
        report["before"] = before.to_dict()
        write_json(record.run_dir / "before.json", before.to_dict())
        if before.cancelled:
            transition(record, "cancelled", "verification_cancelled")
            return record
        if before.timed_out:
            transition(record, "timed_out", "verification_timeout")
            return record
        if before.tests_run != 11 or before.failures < 1 or before.errors or before.skipped:
            transition(record, "failed", "invalid_baseline")
            return record
        write_json(record.run_dir / "worker-config.json", config.to_dict())
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        if config.persistence_dir:
            environment["OH_PERSISTENCE_DIR"] = config.persistence_dir
        command = worker_command if worker_command is not None else [
            sys.executable, "-m", "agent_dev.sdk_worker", str(record.run_dir),
        ]
        process = run_managed(command, workspace, config.timeout_seconds, environment,
                              cancel_event=cancel_event)
        report["worker"] = {"exit_code": process.returncode,
                            "timed_out": process.timed_out, "cancelled": process.cancelled}
        if process.cancelled:
            transition(record, "cancelled", "worker_cancelled")
        elif process.timed_out:
            transition(record, "timed_out", "worker_timeout")
        elif process.returncode != 0:
            transition(record, "failed", "worker_failed")
        else:
            transition(record, "verifying")
            report["fixed_tests_unchanged"] = (
                snapshot_tests(workspace) == hashes == snapshot_tests(fixture_path())
            )
            if not report["fixed_tests_unchanged"]:
                transition(record, "failed", "fixed_tests_changed")
            else:
                after = verify_workspace(workspace, cancel_event=cancel_event)
                report["after"] = after.to_dict()
                write_json(record.run_dir / "after.json", after.to_dict())
                if after.cancelled:
                    transition(record, "cancelled", "verification_cancelled")
                elif after.timed_out:
                    transition(record, "timed_out", "verification_timeout")
                elif after.passed:
                    transition(record, "succeeded")
                else:
                    transition(record, "failed", "verification_failed")
    except ConfigurationError:
        transition(record, "failed", "configuration_error")
    except KeyboardInterrupt:
        transition(record, "cancelled", "user_cancelled")
    except Exception as error:  # noqa: BLE001 -- task boundary must persist a safe failure record
        # Class only: SDK exceptions and subprocess output can contain credentials.
        report["error_type"] = type(error).__name__
        transition(record, "failed", "runner_error")
    finally:
        report["status"] = record.status
        report["reason"] = record.reason
        write_json(record.run_dir / "report.json", report)
    return record
