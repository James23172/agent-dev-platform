import json
import sys
import threading

from agent_dev.config import RunConfig
from agent_dev.development import execute_development
from agent_dev.processes import run_managed
from agent_dev.projects import ProjectStore
from agent_dev.tasks import create_task


def test_execute_existing_task_keeps_uuid(tmp_path):
    (tmp_path / "credentials" / "auth").mkdir(parents=True)
    record = create_task(tmp_path / "runs", "development")
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('Empty')
    execute_development(record, RunConfig("test", persistence_dir=str(tmp_path / "credentials")),
                        store, project['id'], 'work', [], [sys.executable, '-c', 'pass'])
    assert len(list((tmp_path / "runs").iterdir())) == 1
    assert record.status == "needs_review"
    assert json.loads((record.run_dir / "report.json").read_text())["task_id"] == record.id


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
