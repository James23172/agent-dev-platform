from agent_dev.verification import verify_workspace


def test_zero_tests_not_passing(tmp_path):
    assert not verify_workspace(tmp_path).passed


def test_skipped_and_import_errors_not_passing(tmp_path):
    script = ('import unittest\nclass Checks(unittest.TestCase):\n'
              ' @unittest.skip("not exercised")\n def test_one(self): pass\n')
    (tmp_path / 'test_skip.py').write_text(script)
    result = verify_workspace(tmp_path)
    assert result.skipped == 1 and not result.passed
    (tmp_path / 'test_bad.py').write_text('import module_that_does_not_exist\n')
    result = verify_workspace(tmp_path)
    assert result.errors == 1 and not result.passed


def test_timeout_and_cancel(tmp_path):
    from threading import Event

    (tmp_path / 'test_slow.py').write_text('import time\ntime.sleep(10)')
    result = verify_workspace(tmp_path, timeout_seconds=.2)
    assert result.timed_out and not result.passed
    cancel = Event()
    cancel.set()
    result = verify_workspace(tmp_path, cancel_event=cancel)
    assert result.cancelled and not result.passed
