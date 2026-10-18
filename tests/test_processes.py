import os
import signal
import sys
import time

from agent_dev.processes import run_managed


def test_success_and_nonzero(tmp_path):
    result = run_managed([sys.executable, "-c", "print('hello')"], tmp_path, 5)
    assert result.returncode == 0
    assert "hello" in result.stdout_tail
    result = run_managed([sys.executable, "-c", "raise SystemExit(7)"], tmp_path, 5)
    assert result.returncode == 7


def test_timeout_cleans_descendant(tmp_path):
    pid_file = tmp_path / "child.pid"
    marker = tmp_path / "leaked.txt"
    child = f"import time,pathlib;time.sleep(3);pathlib.Path({str(marker)!r}).write_text('leak')"
    parent = (
        "import subprocess,sys,time,pathlib;"
        f"p=subprocess.Popen([sys.executable,'-c',{child!r}]);"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(p.pid));time.sleep(30)"
    )
    result = run_managed([sys.executable, "-c", parent], tmp_path, 0.7)
    assert result.timed_out
    assert pid_file.exists()
    child_id = int(pid_file.read_text())
    if os.name == "nt":
        import subprocess
        check = subprocess.run(
            ["tasklist", "/FI", f"PID eq {child_id}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, check=False,
        )
        assert f'"{child_id}"' not in check.stdout
    else:
        # A killed orphan can briefly remain a zombie until init reaps it.
        for _ in range(20):
            proc_status = __import__("pathlib").Path(f"/proc/{child_id}/stat")
            if not proc_status.exists() or ") Z " in proc_status.read_text():
                break
            time.sleep(0.05)
        else:
            os.kill(child_id, signal.SIGKILL)
            raise AssertionError("child still running")
    assert not marker.exists()


def test_path_with_spaces(tmp_path):
    cwd = tmp_path / "space directory"
    cwd.mkdir()
    result = run_managed([sys.executable, "-c", "import os;print(os.getcwd())"], cwd, 5)
    assert result.returncode == 0
    assert "space directory" in result.stdout_tail


def test_interrupt_becomes_cancelled(tmp_path, monkeypatch):
    import subprocess
    original_wait = subprocess.Popen.wait
    triggered = False

    def interrupt_once(self, *args, **kwargs):
        nonlocal triggered
        if not triggered:
            triggered = True
            raise KeyboardInterrupt
        return original_wait(self, *args, **kwargs)

    monkeypatch.setattr(subprocess.Popen, "wait", interrupt_once)
    result = run_managed([sys.executable, "-c", "import time;time.sleep(30)"], tmp_path, 5)
    assert result.cancelled

