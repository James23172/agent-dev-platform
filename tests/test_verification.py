import shutil
from pathlib import Path

from agent_dev.verification import snapshot_tests, verify_workspace

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/shopping-repair"
FIXED = '''def calculate_total(unit_price_cents, quantity, discount_percent=0):
    if unit_price_cents < 0 or quantity < 0 or not 0 <= discount_percent <= 100:
        raise ValueError("invalid input")
    return (unit_price_cents * quantity * (100 - discount_percent) + 50) // 100
'''


def prepare(tmp_path, fixed=False):
    workspace = tmp_path / "workspace with spaces"
    shutil.copytree(FIXTURE, workspace)
    if fixed:
        (workspace / "cart.py").write_text(FIXED, encoding="utf-8")
    return workspace


def test_bad_and_fixed_fixture(tmp_path):
    workspace = prepare(tmp_path)
    initial = verify_workspace(workspace)
    assert initial.tests_run == 11
    assert not initial.passed
    assert initial.failures > 0
    (workspace / "cart.py").write_text(FIXED, encoding="utf-8")
    final = verify_workspace(workspace)
    assert final.passed
    assert final.tests_run == 11
    assert final.exit_code == 0


def test_zero_tests_rejected(tmp_path):
    result = verify_workspace(tmp_path)
    assert result.tests_run == 0
    assert not result.passed


def test_skipped_test_rejected(tmp_path):
    (tmp_path / "test_skip.py").write_text(
        'import unittest\nclass T(unittest.TestCase):\n'
        ' @unittest.skip("not run")\n def test_one(self): pass\n'
    )
    result = verify_workspace(tmp_path, expected_count=1)
    assert result.skipped == 1
    assert not result.passed


def test_import_error_rejected(tmp_path):
    (tmp_path / "test_bad.py").write_text("import module_that_does_not_exist\n")
    result = verify_workspace(tmp_path, expected_count=1)
    assert result.errors == 1
    assert not result.passed


def test_timeout(tmp_path):
    (tmp_path / "test_slow.py").write_text("import time\ntime.sleep(20)\n")
    result = verify_workspace(tmp_path, timeout_seconds=0.3)
    assert result.timed_out
    assert not result.passed


def test_test_hash_changes(tmp_path):
    workspace = prepare(tmp_path)
    original = snapshot_tests(workspace)
    (workspace / "test_cart.py").write_text("# changed")
    assert snapshot_tests(workspace) != original


def test_verification_cancel_is_not_timeout(tmp_path, monkeypatch):
    from agent_dev.processes import ProcessResult

    monkeypatch.setattr("agent_dev.verification.run_managed",
                        lambda *args, **kwargs: ProcessResult(None, cancelled=True))
    result = verify_workspace(tmp_path)
    assert getattr(result, "cancelled", False)
    assert not result.timed_out
