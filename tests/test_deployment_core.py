import json
import sys
import threading

from agent_dev.config import RunConfig
from agent_dev.processes import run_managed
from agent_dev.runner import execute_task
from agent_dev.tasks import create_task


def test_execute_existing_task_keeps_uuid(tmp_path):
    (tmp_path / "credentials" / "auth").mkdir(parents=True)
    record = create_task(tmp_path / "runs", "shopping-repair")
    result = execute_task(record, RunConfig("test", persistence_dir=str(tmp_path / "credentials")),
                          [sys.executable, "-c", "pass"])
    assert result.id == record.id
    assert len(list((tmp_path / "runs").iterdir())) == 1
    assert result.status == "failed"
    assert json.loads((result.run_dir / "report.json").read_text())["task_id"] == record.id


def test_cancel_event_stops_actual_process(tmp_path):
    cancel = threading.Event()
    timer = threading.Timer(0.3, cancel.set)
    timer.start()
    try:
        result = run_managed([sys.executable, "-c", "import time; time.sleep(30)"],
                             tmp_path, 10, cancel_event=cancel)
    finally:
        timer.cancel()
    assert result.cancelled
    assert not result.timed_out
