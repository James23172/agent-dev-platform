import threading

import pytest

from agent_dev.acceptance import AcceptancePolicy, run_acceptance
from agent_dev.projects import ProjectStore


def project(tmp_path):
    store = ProjectStore(tmp_path / 'projects')
    item = store.create('Acceptance')
    return store, item['id'], store.workspace(item['id'])


def test_python_real_pass_fail_and_zero(tmp_path):
    store, project_id, workspace = project(tmp_path)
    policy = AcceptancePolicy(mode='python')
    result = run_acceptance(store, project_id, policy, tmp_path / 'zero')
    assert result['status'] == 'inconclusive'
    test = workspace / 'test_example.py'
    test.write_text('import unittest\nclass Checks(unittest.TestCase):\n'
                    ' def test_value(self): self.assertEqual(2+2,4)\n')
    result = run_acceptance(store, project_id, policy, tmp_path / 'pass')
    assert result['status'] == 'passed' and result['tests_run'] == 1
    test.write_text(test.read_text().replace('2+2,4', '2+2,5'))
    result = run_acceptance(store, project_id, policy, tmp_path / 'fail')
    assert result['status'] == 'failed' and result['failures'] == 1


def test_unsupported_missing_browser_and_cancel_never_pass(tmp_path, monkeypatch):
    store, project_id, workspace = project(tmp_path)
    assert run_acceptance(store, project_id, AcceptancePolicy(),
                          tmp_path / 'unknown')['status'] == 'inconclusive'
    (workspace / 'index.html').write_text('<h1>hello</h1>')
    monkeypatch.setattr('agent_dev.acceptance.shutil.which', lambda name: None)
    assert run_acceptance(store, project_id, AcceptancePolicy(),
                          tmp_path / 'missing')['status'] == 'inconclusive'
    cancelled = threading.Event()
    cancelled.set()
    assert run_acceptance(store, project_id, AcceptancePolicy(),
                          tmp_path / 'cancel', cancel_event=cancelled)['status'] == 'cancelled'


def test_policy_validation_and_protected_existing_tests(tmp_path):
    with pytest.raises(ValueError):
        AcceptancePolicy(mode='shell')
    with pytest.raises(ValueError):
        AcceptancePolicy(steps=[{'action': 'eval', 'text': 'code'}])
    store, project_id, workspace = project(tmp_path)
    test = workspace / 'test_fixed.py'
    test.write_text('original')
    baseline = store.test_hashes(project_id)
    test.write_text('changed')
    result = run_acceptance(store, project_id, AcceptancePolicy(), tmp_path / 'tampered',
                            baseline_tests=baseline)
    assert result['status'] == 'failed'
    assert result['reason'] == 'existing_tests_changed'


def test_removing_test_package_cannot_hide_failing_tests(tmp_path):
    store, project_id, workspace = project(tmp_path)
    package = workspace / 'tests'
    package.mkdir()
    (package / '__init__.py').write_text('')
    (package / 'test_existing.py').write_text(
        'import unittest\nclass T(unittest.TestCase):\n def test_fail(self): self.fail()\n')
    baseline = store.test_hashes(project_id)
    (package / '__init__.py').unlink()
    (workspace / 'test_smoke.py').write_text(
        'import unittest\nclass T(unittest.TestCase):\n def test_ok(self): pass\n')
    result = run_acceptance(store, project_id, AcceptancePolicy(mode='python'),
                            tmp_path / 'hidden-tests', baseline_tests=baseline)
    assert result['status'] == 'failed'
    assert result['reason'] == 'existing_tests_changed'
