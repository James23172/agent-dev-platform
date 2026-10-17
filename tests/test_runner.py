import json
import sys

import pytest

from agent_dev.config import RunConfig
from agent_dev.runner import fixture_path, run_task
from agent_dev.verification import snapshot_tests

FIXED = '''def calculate_total(unit_price_cents, quantity, discount_percent=0):
    if unit_price_cents < 0 or quantity < 0 or not 0 <= discount_percent <= 100:
        raise ValueError("invalid input")
    return (unit_price_cents * quantity * (100-discount_percent) + 50) // 100
'''


def config(tmp_path, timeout=10):
    auth_root = tmp_path / "local credentials"
    (auth_root / "auth").mkdir(parents=True, exist_ok=True)
    return RunConfig("test-model", persistence_dir=str(auth_root), timeout_seconds=timeout)


@pytest.mark.parametrize("script,status,reason", [
    ("pass", "failed", "verification_failed"),
    (f"from pathlib import Path; Path('cart.py').write_text({FIXED!r})",
     "succeeded", None),
    ("from pathlib import Path; Path('test_cart.py').write_text('# tampered')",
     "failed", "fixed_tests_changed"),
    ("import time; time.sleep(20)", "timed_out", "worker_timeout"),
    ("raise SystemExit(7)", "failed", "worker_failed"),
])
def test_real_process_pipeline(tmp_path, script, status, reason):
    original = snapshot_tests(fixture_path())
    record = run_task("shopping-repair", tmp_path / "runs with spaces",
                      config(tmp_path, 0.5 if status == "timed_out" else 10),
                      [sys.executable, "-c", script])
    assert record.status == status
    assert record.reason == reason
    report = json.loads((record.run_dir / "report.json").read_text())
    assert report["execution_kind"] == "test_worker"
    assert report["before"]["tests_run"] == 11
    assert not report["before"]["passed"]
    assert (record.run_dir / "task.json").is_file()
    assert snapshot_tests(fixture_path()) == original
    if status == "succeeded":
        assert report["after"]["passed"]
        assert report["fixed_tests_unchanged"]


def test_configuration_error_has_record(tmp_path):
    record = run_task("shopping-repair", tmp_path, RunConfig(""))
    assert record.status == "failed"
    assert record.reason == "configuration_error"
    assert (record.run_dir / "report.json").is_file()


def test_unknown_task_rejected_without_work(tmp_path):
    with pytest.raises(ValueError, match="unknown task"):
        run_task("../arbitrary", tmp_path, RunConfig(""))
    assert list(tmp_path.iterdir()) == []


def test_baseline_cancel_preserves_status(tmp_path, monkeypatch):
    from agent_dev.verification import VerificationResult

    result = VerificationResult()
    result.cancelled = True
    monkeypatch.setattr("agent_dev.runner.verify_workspace", lambda *a, **k: result)
    record = run_task("shopping-repair", tmp_path / "runs", config(tmp_path))
    assert record.status == "cancelled"


def test_baseline_timeout_preserves_status(tmp_path, monkeypatch):
    from agent_dev.verification import VerificationResult

    monkeypatch.setattr("agent_dev.runner.verify_workspace",
                        lambda *a, **k: VerificationResult(timed_out=True))
    record = run_task("shopping-repair", tmp_path / "runs", config(tmp_path))
    assert record.status == "timed_out"


def test_source_fixture_changes_are_rejected(tmp_path, monkeypatch):
    import shutil

    source = tmp_path / "source fixture"
    shutil.copytree(fixture_path(), source)
    monkeypatch.setattr("agent_dev.runner.fixture_path", lambda: source)
    script = (f"from pathlib import Path; Path('cart.py').write_text({FIXED!r}); "
              f"Path({str(source / 'test_cart.py')!r}).write_text('# changed source')")
    record = run_task("shopping-repair", tmp_path / "runs", config(tmp_path),
                      [sys.executable, "-c", script])
    assert record.status == "failed"
    assert record.reason == "fixed_tests_changed"
