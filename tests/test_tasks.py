import json
from uuid import UUID

import pytest

from agent_dev.tasks import create_task, save_task, transition


def test_unique_tasks_and_persistence(tmp_path):
    first = create_task(tmp_path, "shopping-repair")
    second = create_task(tmp_path, "shopping-repair")
    assert UUID(first.id)
    assert first.id != second.id
    assert first.status == "created"
    assert first.run_dir.is_dir()
    assert json.loads((first.run_dir / "task.json").read_text())["id"] == first.id


def test_state_transitions_and_terminal_guard(tmp_path):
    task = create_task(tmp_path, "shopping-repair")
    for status in ("running", "verifying", "succeeded"):
        transition(task, status)
    with pytest.raises(ValueError, match="transition"):
        transition(task, "running")


def test_configuration_failure_persists_unicode(tmp_path):
    task = create_task(tmp_path, "shopping-repair")
    transition(task, "failed", "configuration_error: 模型未配置")
    save_task(task)
    data = json.loads((task.run_dir / "task.json").read_text(encoding="utf-8"))
    assert data["reason"] == "configuration_error: 模型未配置"


def test_existing_directory_is_not_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr("agent_dev.tasks.uuid4", lambda: "fixed-id")
    create_task(tmp_path, "shopping-repair")
    with pytest.raises(FileExistsError):
        create_task(tmp_path, "shopping-repair")


def test_failure_transition_from_running(tmp_path):
    task = create_task(tmp_path, "shopping-repair")
    transition(task, "running")
    transition(task, "timed_out", "timeout")
    assert task.status == "timed_out"
