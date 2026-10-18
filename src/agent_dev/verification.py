"""Run project unittest checks in a fresh process, independently of the agent."""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Event

from agent_dev.processes import run_managed


@dataclass
class VerificationResult:
    tests_run: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    exit_code: int | None = None
    timed_out: bool = False
    passed: bool = False
    output_summary: str = ""
    cancelled: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def snapshot_tests(workspace: Path) -> dict[str, str]:
    result = {}
    for path in sorted(workspace.rglob("test*.py")):
        if path.is_symlink() or not path.resolve().is_relative_to(workspace.resolve()):
            raise ValueError("test path escapes workspace")
        result[str(path.relative_to(workspace))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def verify_workspace(
    workspace: Path, expected_count: int | None = None, timeout_seconds: float = 30,
    cancel_event: Event | None = None,
) -> VerificationResult:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    with tempfile.TemporaryDirectory(prefix="agent-dev-verify-") as directory:
        result_path = Path(directory) / "result.json"
        completed = run_managed(
                [sys.executable, "-m", "agent_dev.verification", "_probe",
                 str(workspace.resolve()), str(result_path)],
                cwd=workspace, env=environment, timeout_seconds=timeout_seconds,
                cancel_event=cancel_event,
            )
        if completed.cancelled:
            return VerificationResult(cancelled=True, output_summary="verification cancelled")
        if completed.timed_out:
            return VerificationResult(timed_out=True, output_summary="verification timed out")
        if not result_path.is_file():
            return VerificationResult(
                exit_code=completed.returncode, output_summary="verification result missing"
            )
        try:
            data = json.loads(result_path.read_text(encoding="utf-8"))
            counts = [data[key] for key in ("tests_run", "failures", "errors", "skipped")]
            if any(type(number) is not int or number < 0 for number in counts):
                raise ValueError("invalid counts")
            result = VerificationResult(
                *counts, exit_code=completed.returncode,
                output_summary=f"Ran {counts[0]} tests; failures={counts[1]}, "
                f"errors={counts[2]}, skipped={counts[3]}",
            )
        except (ValueError, KeyError, TypeError):
            return VerificationResult(
                exit_code=completed.returncode, output_summary="invalid verification result"
            )
        result.passed = (
            result.tests_run > 0 and (expected_count is None or result.tests_run == expected_count)
            and result.failures == result.errors == result.skipped == 0
            and result.exit_code == 0
        )
        return result


def probe(workspace: Path, result_path: Path) -> int:
    sys.path.insert(0, str(workspace))
    suite = unittest.defaultTestLoader.discover(str(workspace), pattern="test*.py")
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=2).run(suite)
    # Only counts cross the trust boundary; tracebacks may contain arbitrary user data.
    result_path.write_text(json.dumps({
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
    }), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "_probe":
        raise SystemExit(2)
    raise SystemExit(probe(Path(sys.argv[2]), Path(sys.argv[3])))
